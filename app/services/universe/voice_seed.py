from __future__ import annotations

import hashlib
import shutil
from pathlib import Path

from core.logger import get_logger
from services.compute_hub.client import ComputeHubClient
from services.compute_hub.models import HubJob
from services.universe.registry import UniverseRegistry

logger = get_logger(__name__)

_DEFAULT_SAMPLE_TEXT = "This is my natural speaking voice. Every story deserves patience, honesty, and clarity."


def generate_voice_seed(
    universe_id: str,
    char_id: str,
    *,
    sample_text: str = _DEFAULT_SAMPLE_TEXT,
    language: str = "en",
    registry: UniverseRegistry | None = None,
) -> str:
    """Auto-generate a canonical character voice seed WAV from voice_profile text (Qwen3-TTS VoiceDesign)."""
    reg = registry or UniverseRegistry()
    sheet = reg.load_character(universe_id, char_id)
    profile_text = (sheet.voice_profile or sheet.immutable_traits or f"Clear natural voice for {sheet.display_name}").strip()

    digest = hashlib.sha256(f"{universe_id}|{char_id}|{profile_text}|{sample_text}".encode("utf-8")).hexdigest()[:12]
    job = HubJob(
        job_id=f"voicedesign_{digest}",
        project="clawupload",
        task_type="tts_voice_design",
        preferred_gpu_tier="T4_light",
        inputs={
            "text": sample_text,
            "language": language,
            "voice_profile": profile_text,
            "character_id": char_id,
            "engine": "qwen3_tts",
        },
    )
    res = ComputeHubClient().request_and_wait(job, enqueue_if_offline=False)
    if res.status != "hit" or not res.paths:
        raise RuntimeError(
            f"Voice seed generation requires an online GPU Colab Hub with Qwen3-TTS VoiceDesign "
            f"(status={res.status}, error={res.error or 'none'}). "
            f"Alternatively upload a custom WAV or select a Kokoro preset."
        )
    wavs = [p for p in res.paths if p.suffix.lower() in (".wav", ".mp3")]
    if not wavs:
        raise RuntimeError(f"Colab Hub voice design returned no audio files for {char_id}")

    voices_dir = reg.universe_path(universe_id) / "characters" / "voices"
    voices_dir.mkdir(parents=True, exist_ok=True)
    dest = voices_dir / f"{char_id}.wav"
    shutil.copy2(wavs[0], dest)
    rel = str(Path("characters") / "voices" / f"{char_id}.wav")
    reg.set_character_voice(universe_id, char_id, speaker_wav=str(dest), voice_engine="qwen3_tts")
    logger.info("Locked canonical voice seed for %s/%s -> %s", universe_id, char_id, dest)
    return rel
