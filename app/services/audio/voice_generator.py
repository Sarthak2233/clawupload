"""
XTTS-based voice generator for scene-level narration.

Supports:
- XTTS v2 via self-hosted service (primary)
- gTTS fallback for simple cases
- Scene-by-scene synthesis with emotion/pace metadata
- Content-hash based caching to avoid re-synthesis
"""

from __future__ import annotations

import hashlib
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import requests
from gtts import gTTS
from pydub import AudioSegment

from core.logger import get_logger
from services.audio.voice_cache import CACHE_DIR, clear_voice_cache, ensure_cache_dir
from services.observability.run_trace import emit_route_decision

logger = get_logger(__name__)

Provider = Literal["xtts", "gtts"]

# Re-export for existing callers / tests
__all__ = ["clear_voice_cache", "CACHE_DIR"]


@dataclass
class VoiceConfig:
    """Configuration for voice generation."""
    provider: Provider = "xtts"
    speaker_wav: str | None = None
    language: str = "en"
    base_speed: float = 1.0
    xtts_service_url: str = "http://localhost:8020"
    
    emotion_speed_modifiers: dict | None = None
    pace_speed_modifiers: dict | None = None
    
    def __post_init__(self):
        if self.emotion_speed_modifiers is None:
            self.emotion_speed_modifiers = {
                "calm": 0.9,
                "reflective": 0.85,
                "mysterious": 0.92,
                "intense": 1.1,
                "neutral": 1.0,
            }
        if self.pace_speed_modifiers is None:
            self.pace_speed_modifiers = {
                "slow": 0.85,
                "medium": 1.0,
                "fast": 1.15,
            }


def _content_hash(
    text: str,
    emotion: str,
    pace: str,
    provider: str,
    *,
    language: str = "en",
    speaker_wav: str | None = None,
) -> str:
    """Generate a hash for caching based on content, voice engine, language, and speaker ref."""
    speaker_sig = ""
    if speaker_wav:
        try:
            p = Path(speaker_wav)
            if p.is_file():
                speaker_sig = hashlib.sha256(p.read_bytes()).hexdigest()[:12]
            else:
                speaker_sig = str(speaker_wav)
        except OSError:
            speaker_sig = str(speaker_wav)
    content = f"{text}|{emotion}|{pace}|{provider}|{language}|{speaker_sig}"
    return hashlib.sha256(content.encode("utf-8")).hexdigest()[:16]


def _get_cached_path(cache_key: str) -> str | None:
    """Check if cached audio exists."""
    ensure_cache_dir()
    cached = os.path.join(CACHE_DIR, f"{cache_key}.wav")
    if os.path.exists(cached):
        return cached
    return None


def _save_to_cache(audio_path: str, cache_key: str) -> str:
    """Copy/move generated audio to cache."""
    ensure_cache_dir()
    cached_path = os.path.join(CACHE_DIR, f"{cache_key}.wav")
    
    audio = AudioSegment.from_file(audio_path)
    audio.export(cached_path, format="wav")
    
    return cached_path


# ─────────────────────────────────────────────────────────────────────────────
# XTTS SERVICE CLIENT
# ─────────────────────────────────────────────────────────────────────────────


def _check_xtts_service(base_url: str) -> bool:
    """Check if XTTS service is available."""
    try:
        resp = requests.get(f"{base_url}/health", timeout=5)
        return resp.status_code == 200
    except Exception:
        return False


def _ensure_voice_cloning_setup(config: VoiceConfig):
    """
    Ensure the speaker reference file is ready.
    If my_voice.mp3 exists but my_voice.wav doesn't, convert it.
    """
    if not config.speaker_wav:
        return

    wav_path = Path(config.speaker_wav)
    mp3_path = wav_path.with_suffix(".mp3")

    if not wav_path.exists() and mp3_path.exists():
        logger.info("Found %s but no .wav. Automatically converting for XTTS...", mp3_path.name)
        try:
            audio = AudioSegment.from_mp3(str(mp3_path))
            audio.export(str(wav_path), format="wav")
            logger.info("Successfully converted %s to %s", mp3_path.name, wav_path.name)
        except Exception as e:
            logger.error("Failed to convert %s to WAV: %s", mp3_path.name, e)


def _generate_xtts(
    text: str,
    output_path: str,
    config: VoiceConfig,
    emotion: str = "neutral",
    pace: str = "medium",
) -> bool:
    """
    Generate audio via XTTS service.
    """
    _ensure_voice_cloning_setup(config)
    
    base_url = config.xtts_service_url.rstrip("/")
    
    speed = config.base_speed
    speed *= (config.emotion_speed_modifiers or {}).get(emotion, 1.0)
    speed *= (config.pace_speed_modifiers or {}).get(pace, 1.0)
    
    payload = {
        "text": text,
        "language": config.language,
        "speed": speed,
    }
    
    if config.speaker_wav:
        if not Path(config.speaker_wav).exists():
            logger.error("CRITICAL: Speaker reference WAV missing at %s. Cloning will fail.", config.speaker_wav)
            return False
        payload["speaker_wav"] = config.speaker_wav
    else:
        logger.warning("No speaker_wav provided for XTTS. Falling back to default system voice.")
        payload["speaker"] = "Ana-Maria-Lucia"
    
    try:
        resp = requests.post(
            f"{base_url}/tts_to_file",
            json=payload,
            timeout=120,
        )
        
        if resp.status_code != 200:
            logger.warning("XTTS service returned %d: %s", resp.status_code, resp.text)
            return False
        
        with open(output_path, "wb") as f:
            f.write(resp.content)
        
        return True
        
    except requests.exceptions.ConnectionError:
        logger.warning("Cannot connect to XTTS service at %s", base_url)
        return False
    except Exception as exc:
        logger.error("XTTS generation failed: %s", exc)
        return False


def _generate_xtts_streaming(
    text: str,
    output_path: str,
    config: VoiceConfig,
    emotion: str = "neutral",
    pace: str = "medium",
) -> bool:
    """
    Generate audio via XTTS streaming API for longer texts.
    """
    _ensure_voice_cloning_setup(config)
    
    base_url = config.xtts_service_url.rstrip("/")
    
    speed = config.base_speed
    speed *= (config.emotion_speed_modifiers or {}).get(emotion, 1.0)
    speed *= (config.pace_speed_modifiers or {}).get(pace, 1.0)
    
    payload = {
        "text": text,
        "language": config.language,
        "speed": speed,
        "stream_chunk_size": 20,
    }
    
    if config.speaker_wav:
        if not Path(config.speaker_wav).exists():
            logger.error("CRITICAL: Speaker reference WAV missing at %s. Cloning will fail.", config.speaker_wav)
            return False
        payload["speaker_wav"] = config.speaker_wav
    else:
        payload["speaker"] = "Ana-Maria-Lucia"
    
    try:
        with requests.post(
            f"{base_url}/tts_stream",
            json=payload,
            stream=True,
            timeout=180,
        ) as resp:
            if resp.status_code != 200:
                logger.warning("XTTS stream returned %d", resp.status_code)
                return False
            
            with open(output_path, "wb") as f:
                for chunk in resp.iter_content(chunk_size=8192):
                    if chunk:
                        f.write(chunk)
        
        return True
        
    except Exception as exc:
        logger.error("XTTS streaming failed: %s", exc)
        return False


# ─────────────────────────────────────────────────────────────────────────────
# gTTS FALLBACK
# ─────────────────────────────────────────────────────────────────────────────


def _generate_gtts(
    text: str,
    output_path: str,
    language: str = "en",
) -> bool:
    """Generate audio via gTTS (fallback)."""
    try:
        tts = gTTS(text=text, lang=language, slow=False)
        
        mp3_path = output_path.replace(".wav", ".mp3")
        tts.save(mp3_path)
        
        audio = AudioSegment.from_mp3(mp3_path)
        audio.export(output_path, format="wav")
        
        os.remove(mp3_path)
        
        return True
    except Exception as exc:
        logger.error("gTTS generation failed: %s", exc)
        return False


# ─────────────────────────────────────────────────────────────────────────────
# PUBLIC API
# ─────────────────────────────────────────────────────────────────────────────


def generate_scene_voice(
    text: str,
    scene_index: int,
    output_dir: str,
    config: VoiceConfig | None = None,
    emotion: str = "neutral",
    pace: str = "medium",
    use_cache: bool = True,
) -> str | None:
    """
    Generate voice audio for a single scene.
    
    Args:
        text: Scene narration text.
        scene_index: Index for output filename.
        output_dir: Directory to save output.
        config: Voice generation configuration.
        emotion: Scene emotion for speed modulation.
        pace: Scene pace for speed modulation.
        use_cache: Whether to use content-hash caching.
    
    Returns:
        Path to generated WAV file, or None on failure.
    """
    config = config or VoiceConfig()
    os.makedirs(output_dir, exist_ok=True)
    
    cache_key = _content_hash(
        text,
        emotion,
        pace,
        config.provider,
        language=config.language,
        speaker_wav=config.speaker_wav,
    )
    if use_cache:
        cached = _get_cached_path(cache_key)
        if cached:
            emit_route_decision(
                task_type="tts_batch",
                scene_index=scene_index,
                chosen_backend="cache",
                reason="cache_hit",
            )
            logger.info("Scene %d: using cached voice (%s)", scene_index, cache_key[:8])
            return cached
    
    output_path = os.path.join(output_dir, f"scene_{scene_index:03d}_voice.wav")
    
    success = False

    # Opt-in Colab Compute Hub batch TTS check (default Qwen3-TTS Apache 2.0; falls through to gTTS)
    try:
        from services.compute_hub.client import (
            ComputeHubClient,
            should_route_to_hub,
            skip_local_ai as _skip_local,
            tts_engine as _tts_engine,
        )
        from services.compute_hub.models import HubJob

        if should_route_to_hub("tts_batch"):
            client = ComputeHubClient()
            engine_name = (
                config.provider
                if config.provider in ("qwen3_tts", "kokoro", "zonos")
                else _tts_engine()
            )
            hub_job = HubJob(
                job_id=f"voice_{cache_key}",
                project="clawupload",
                task_type="tts_batch",
                preferred_gpu_tier="T4_light",
                inputs={
                    "text": text,
                    "emotion": emotion,
                    "pace": pace,
                    "language": config.language,
                    "engine": engine_name,
                },
            )
            hb = client.read_heartbeat()
            if hb.online and config.speaker_wav and os.path.isfile(config.speaker_wav):
                try:
                    hub_job.inputs["speaker_ref"] = client.stage_input_file(
                        hub_job, config.speaker_wav, "speaker.wav"
                    )
                except Exception as stage_exc:
                    logger.debug("Skipping speaker_wav staging: %s", stage_exc)
            hub_res = client.request_and_wait(hub_job, enqueue_if_offline=False)
            if hub_res.status == "hit" and hub_res.paths:
                import shutil

                wavs = [p for p in hub_res.paths if p.suffix.lower() in (".wav", ".mp3")]
                if wavs:
                    shutil.copy2(wavs[0], output_path)
                    success = True
        skip_local = _skip_local()
    except Exception:
        skip_local = False

    if not success and config.provider == "xtts" and not skip_local:
        if _check_xtts_service(config.xtts_service_url):
            if len(text) > 500:
                success = _generate_xtts_streaming(
                    text, output_path, config, emotion, pace
                )
            else:
                success = _generate_xtts(
                    text, output_path, config, emotion, pace
                )
        else:
            logger.warning(
                "XTTS service not available at %s, falling back to gTTS",
                config.xtts_service_url,
            )
    
    if not success:
        emit_route_decision(
            task_type="tts_batch",
            scene_index=scene_index,
            chosen_backend="gtts",
            reason="gtts_fallback",
        )
        logger.info("Scene %d: using gTTS fallback", scene_index)
        success = _generate_gtts(text, output_path, config.language)
    
    if success:
        if use_cache:
            _save_to_cache(output_path, cache_key)
        logger.info(
            "Scene %d: voice generated (%s, emotion=%s, pace=%s)",
            scene_index,
            config.provider,
            emotion,
            pace,
        )
        return output_path
    
    logger.error("Scene %d: voice generation failed", scene_index)
    return None


def generate_all_scene_voices(
    scenes: list,
    output_dir: str,
    config: VoiceConfig | None = None,
    use_cache: bool = True,
) -> list[str | None]:
    """
    Generate voice audio for all scenes.
    
    Args:
        scenes: List of Scene dataclass instances with text, emotion, pace.
        output_dir: Directory to save outputs.
        config: Voice generation configuration.
        use_cache: Whether to use content-hash caching.
    
    Returns:
        List of paths to generated WAV files (or None for failures).
    """
    config = config or VoiceConfig()
    voice_paths: list[str | None] = []
    
    try:
        from services.compute_hub.client import skip_local_ai as _skip_local

        skip_local = _skip_local()
    except Exception:
        skip_local = False

    xtts_available = (
        not skip_local
        and config.provider == "xtts"
        and _check_xtts_service(config.xtts_service_url)
    )

    if config.provider == "xtts" and not xtts_available and not skip_local:
        logger.warning(
            "XTTS service not available, all scenes will use gTTS fallback"
        )
    
    for scene in scenes:
        path = generate_scene_voice(
            text=scene.text,
            scene_index=scene.index,
            output_dir=output_dir,
            config=config,
            emotion=getattr(scene, "emotion", "neutral"),
            pace=getattr(scene, "pace", "medium"),
            use_cache=use_cache,
        )
        voice_paths.append(path)
    
    success_count = sum(1 for p in voice_paths if p is not None)
    logger.info(
        "Voice generation complete: %d/%d scenes successful",
        success_count,
        len(scenes),
    )
    
    return voice_paths


def get_voice_config_from_pipeline(pipeline_config: dict) -> VoiceConfig:
    """
    Extract VoiceConfig from pipeline configuration.
    
    Expected config keys under 'voice':
        provider: xtts | gtts
        speaker_wav: path to reference audio
        language: en
        base_speed: 1.0
        xtts_service_url: http://localhost:8020
    """
    voice_cfg = pipeline_config.get("voice", {})
    
    return VoiceConfig(
        provider=voice_cfg.get("provider", "xtts"),
        speaker_wav=voice_cfg.get("speaker_wav"),
        language=voice_cfg.get("language", pipeline_config.get("tts_language", "en")),
        base_speed=float(voice_cfg.get("base_speed", 1.0)),
        xtts_service_url=voice_cfg.get(
            "xtts_service_url",
            os.getenv("XTTS_SERVICE_URL", "http://localhost:8020"),
        ),
        emotion_speed_modifiers=voice_cfg.get("emotion_speed_modifiers"),
        pace_speed_modifiers=voice_cfg.get("pace_speed_modifiers"),
    )

