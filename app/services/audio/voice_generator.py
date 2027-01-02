"""Unified voice generator for Shorts, Long, and Movie narration & dialogue.

Single canonical engine ID (stored in ``voice.provider``):
- ``colab_hub:<engine>``  (``qwen3_tts`` | ``kokoro`` | ``zonos`` | ``xtts_v2``)
  → runs on Colab Hub first; on offline/fail, falls back to OpenRouter TTS (if enabled
    and key set), then ``gTTS``.
- ``openrouter:<slug>``   (e.g. ``openrouter:inworld/tts-2-flash``)
  → runs OpenRouter ``POST /api/v1/audio/speech`` directly; falls back to ``gTTS``.
- ``gtts``                → runs free CPU ``gTTS`` directly.

Local laptop XTTS server probing has been removed; ``xtts_v2`` lives strictly inside
the zero-tunnel Google Colab Compute Hub (CPML non-commercial).
"""

from __future__ import annotations

import hashlib
import os
import shutil
from dataclasses import dataclass
from pathlib import Path

from gtts import gTTS
from pydub import AudioSegment

from core.logger import get_logger
from services.audio.voice_cache import CACHE_DIR, clear_voice_cache, ensure_cache_dir
from services.observability.run_trace import emit_route_decision
from utils.openrouter import get_openrouter_api_key

logger = get_logger(__name__)

COLAB_TTS_ENGINES = ("qwen3_tts", "kokoro", "zonos", "xtts_v2")
DEFAULT_VOICE_ENGINE = "colab_hub:qwen3_tts"
DEFAULT_OPENROUTER_TTS_MODEL = "inworld/tts-2-flash"

# Re-export for existing callers / tests
__all__ = [
    "CACHE_DIR",
    "COLAB_TTS_ENGINES",
    "DEFAULT_OPENROUTER_TTS_MODEL",
    "DEFAULT_VOICE_ENGINE",
    "VoiceConfig",
    "clear_voice_cache",
    "generate_all_scene_voices",
    "generate_scene_voice",
    "get_voice_config_from_pipeline",
    "normalize_voice_engine",
    "parse_voice_engine",
]


def normalize_voice_engine(raw: str | None) -> str:
    """Normalize canonical or legacy voice provider strings to ``colab_hub:* | openrouter:* | gtts``."""
    val = str(raw or "").strip()
    if not val:
        return DEFAULT_VOICE_ENGINE
    low = val.lower()
    if low in ("gtts", "gtts_fallback"):
        return "gtts"
    if low.startswith("colab_hub:"):
        engine = low.removeprefix("colab_hub:").strip()
        if engine == "xtts":
            engine = "xtts_v2"
        return f"colab_hub:{engine if engine in COLAB_TTS_ENGINES else 'qwen3_tts'}"
    if low.startswith("colab_hub_"):
        engine = low.removeprefix("colab_hub_").strip()
        if engine == "xtts":
            engine = "xtts_v2"
        return f"colab_hub:{engine if engine in COLAB_TTS_ENGINES else 'qwen3_tts'}"
    if low.startswith("openrouter:"):
        slug = val[len("openrouter:"):].strip()
        return f"openrouter:{slug}" if slug else f"openrouter:{DEFAULT_OPENROUTER_TTS_MODEL}"
    if low in COLAB_TTS_ENGINES:
        return f"colab_hub:{low}"
    if low == "xtts":
        return "colab_hub:xtts_v2"
    if "/" in val:
        return f"openrouter:{val}"
    return DEFAULT_VOICE_ENGINE


def parse_voice_engine(raw: str | None) -> tuple[str, str]:
    """Return ``(backend, engine_or_slug)`` where backend is ``colab_hub | openrouter | gtts``."""
    norm = normalize_voice_engine(raw)
    if norm == "gtts":
        return "gtts", "gtts"
    if norm.startswith("openrouter:"):
        return "openrouter", norm.removeprefix("openrouter:")
    return "colab_hub", norm.removeprefix("colab_hub:")


@dataclass
class VoiceConfig:
    """Configuration for unified voice generation."""

    provider: str = DEFAULT_VOICE_ENGINE
    speaker_wav: str | None = None
    voice_preset: str | None = None
    language: str = "en"
    base_speed: float = 1.0
    openrouter_fallback_enabled: bool = True
    openrouter_tts_model: str = DEFAULT_OPENROUTER_TTS_MODEL
    openrouter_voice: str = ""

    emotion_speed_modifiers: dict | None = None
    pace_speed_modifiers: dict | None = None

    def __post_init__(self) -> None:
        self.provider = normalize_voice_engine(self.provider)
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


def _effective_speed(config: VoiceConfig, emotion: str, pace: str) -> float:
    speed = float(config.base_speed or 1.0)
    speed *= float((config.emotion_speed_modifiers or {}).get(emotion, 1.0))
    speed *= float((config.pace_speed_modifiers or {}).get(pace, 1.0))
    return max(0.5, min(2.0, speed))


def _content_hash(
    text: str,
    emotion: str,
    pace: str,
    provider: str,
    *,
    language: str = "en",
    speaker_wav: str | None = None,
    voice_preset: str | None = None,
    openrouter_voice: str = "",
) -> str:
    """Generate a hash for caching based on content, engine, language, speaker ref, and preset."""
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
    voice_sig = (voice_preset or openrouter_voice or "").strip()
    content = f"{text}|{emotion}|{pace}|{provider}|{language}|{speaker_sig}|{voice_sig}"
    return hashlib.sha256(content.encode("utf-8")).hexdigest()[:16]


def _get_cached_path(cache_key: str) -> str | None:
    ensure_cache_dir()
    cached = os.path.join(CACHE_DIR, f"{cache_key}.wav")
    if os.path.exists(cached):
        return cached
    return None


def _save_to_cache(audio_path: str, cache_key: str) -> str:
    ensure_cache_dir()
    cached_path = os.path.join(CACHE_DIR, f"{cache_key}.wav")
    audio = AudioSegment.from_file(audio_path)
    audio.export(cached_path, format="wav")
    return cached_path


def _generate_gtts(text: str, output_path: str, language: str = "en") -> bool:
    """Generate audio via gTTS (free CPU engine / final safety net)."""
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


def _try_colab_hub_tts(
    *,
    text: str,
    output_path: str,
    cache_key: str,
    config: VoiceConfig,
    engine: str,
    emotion: str,
    pace: str,
) -> bool:
    try:
        from services.compute_hub.client import ComputeHubClient, should_route_to_hub
        from services.compute_hub.models import HubJob

        if not should_route_to_hub("tts_batch"):
            return False
        client = ComputeHubClient()
        inputs: dict[str, object] = {
            "text": text,
            "emotion": emotion,
            "pace": pace,
            "language": config.language,
            "engine": engine,
        }
        if config.voice_preset:
            inputs["voice_preset"] = config.voice_preset
        hub_job = HubJob(
            job_id=f"voice_{cache_key}",
            project="clawupload",
            task_type="tts_batch",
            preferred_gpu_tier="T4_light",
            inputs=inputs,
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
            wavs = [p for p in hub_res.paths if p.suffix.lower() in (".wav", ".mp3")]
            if wavs:
                shutil.copy2(wavs[0], output_path)
                return True
        return False
    except Exception as exc:
        logger.debug("Colab Hub TTS skipped (%s)", exc)
        return False


def _try_openrouter_tts(
    *,
    text: str,
    output_path: str,
    model_slug: str,
    config: VoiceConfig,
    emotion: str,
    pace: str,
) -> bool:
    from services.audio.openrouter_tts import synthesize_openrouter_tts

    voice_id = (config.voice_preset or config.openrouter_voice or "").strip() or None
    speed = _effective_speed(config, emotion, pace)
    return synthesize_openrouter_tts(
        text,
        output_path,
        model=model_slug,
        voice=voice_id,
        speed=speed,
    )


def generate_scene_voice(
    text: str,
    scene_index: int,
    output_dir: str,
    config: VoiceConfig | None = None,
    emotion: str = "neutral",
    pace: str = "medium",
    use_cache: bool = True,
) -> str | None:
    """Generate voice audio for a single scene using the user's selected main voice engine."""
    config = config or VoiceConfig()
    os.makedirs(output_dir, exist_ok=True)
    backend, engine = parse_voice_engine(config.provider)

    cache_key = _content_hash(
        text,
        emotion,
        pace,
        normalize_voice_engine(config.provider),
        language=config.language,
        speaker_wav=config.speaker_wav,
        voice_preset=config.voice_preset,
        openrouter_voice=config.openrouter_voice,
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
    chosen_backend = "gtts"
    chosen_reason = "selected_main"

    if backend == "openrouter":
        if _try_openrouter_tts(
            text=text,
            output_path=output_path,
            model_slug=engine,
            config=config,
            emotion=emotion,
            pace=pace,
        ):
            success = True
            chosen_backend = f"openrouter:{engine}"
            chosen_reason = "selected_main"
        else:
            chosen_reason = "openrouter_error_gtts_fallback"
    elif backend == "gtts":
        success = _generate_gtts(text, output_path, config.language)
        chosen_backend = "gtts"
        chosen_reason = "selected_main"
    else:
        # colab_hub:<engine> selected as main engine
        if _try_colab_hub_tts(
            text=text,
            output_path=output_path,
            cache_key=cache_key,
            config=config,
            engine=engine,
            emotion=emotion,
            pace=pace,
        ):
            success = True
            chosen_backend = f"colab_hub:{engine}"
            chosen_reason = "selected_main"
        else:
            allow_or_fb = False
            try:
                from services.compute_hub.client import failover_to_openrouter

                allow_or_fb = bool(
                    config.openrouter_fallback_enabled
                    and failover_to_openrouter()
                    and get_openrouter_api_key()
                )
            except Exception:
                allow_or_fb = False
            if allow_or_fb and config.openrouter_tts_model:
                if _try_openrouter_tts(
                    text=text,
                    output_path=output_path,
                    model_slug=config.openrouter_tts_model,
                    config=config,
                    emotion=emotion,
                    pace=pace,
                ):
                    success = True
                    chosen_backend = f"openrouter:{config.openrouter_tts_model.removeprefix('openrouter:')}"
                    chosen_reason = "colab_offline_openrouter_fallback"
                else:
                    chosen_reason = "openrouter_fallback_failed_gtts"
            else:
                chosen_reason = "colab_offline_gtts_fallback"

    if not success and backend != "gtts":
        emit_route_decision(
            task_type="tts_batch",
            scene_index=scene_index,
            chosen_backend="gtts",
            reason=chosen_reason,
        )
        logger.info("Scene %d: using gTTS (%s)", scene_index, chosen_reason)
        success = _generate_gtts(text, output_path, config.language)
        chosen_backend = "gtts"
    elif success:
        emit_route_decision(
            task_type="tts_batch",
            scene_index=scene_index,
            chosen_backend=chosen_backend,
            reason=chosen_reason,
        )

    if success:
        if use_cache:
            _save_to_cache(output_path, cache_key)
        logger.info(
            "Scene %d: voice generated (%s, reason=%s, emotion=%s, pace=%s)",
            scene_index,
            chosen_backend,
            chosen_reason,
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
    """Generate voice audio for all scenes using the configured unified voice engine."""
    config = config or VoiceConfig()
    voice_paths: list[str | None] = []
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
    """Extract unified VoiceConfig from pipeline configuration."""
    voice_cfg = pipeline_config.get("voice", {}) or {}
    return VoiceConfig(
        provider=normalize_voice_engine(voice_cfg.get("provider", DEFAULT_VOICE_ENGINE)),
        speaker_wav=voice_cfg.get("speaker_wav"),
        voice_preset=voice_cfg.get("voice_preset"),
        language=str(voice_cfg.get("language", pipeline_config.get("tts_language", "en"))),
        base_speed=float(voice_cfg.get("base_speed", 1.0)),
        openrouter_fallback_enabled=bool(voice_cfg.get("openrouter_fallback_enabled", True)),
        openrouter_tts_model=str(voice_cfg.get("openrouter_tts_model") or DEFAULT_OPENROUTER_TTS_MODEL),
        openrouter_voice=str(voice_cfg.get("openrouter_voice") or ""),
        emotion_speed_modifiers=voice_cfg.get("emotion_speed_modifiers"),
        pace_speed_modifiers=voice_cfg.get("pace_speed_modifiers"),
    )
