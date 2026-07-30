import os

from pydub import AudioSegment

from core.constants import TEMP_AUDIO_DIR
from core.logger import get_logger
from services.audio.voice_generator import (
    VoiceConfig,
    generate_scene_voice,
)
from services.media.music_selector import classify_script_mood, get_music_path
from utils.parallel import run_parallel

logger = get_logger(__name__)


def _resolve_music_file(
    script: str,
    *,
    include_music: bool,
    music_path: str | None,
) -> str | None:
    if not include_music:
        logger.info("Background music disabled")
        return None
    if music_path:
        # Explicit path must already be allowed + exist (CLI/Celery enforce);
        # re-check here so direct callers cannot silently fall back.
        from utils.audio_options import enforce_music_path

        resolved = enforce_music_path(music_path)
        logger.info("Using explicit background music: %s", resolved)
        return resolved
    mood = classify_script_mood(script)
    logger.info("Determined script mood: %s", mood)
    return get_music_path(mood)


def _overlay_music(
    voiceover: AudioSegment,
    music_file: str | None,
    music_volume_db: int,
) -> AudioSegment:
    if not music_file:
        return voiceover
    try:
        music = AudioSegment.from_file(music_file)
        loops_needed = int(len(voiceover) / max(len(music), 1)) + 1
        music = music * loops_needed
        music = music[: len(voiceover)]
        music = music.fade_in(2000).fade_out(2000)
        logger.info("Using background music: %s", music_file)
        return voiceover.overlay(music + music_volume_db)
    except Exception as exc:
        logger.warning(
            "Failed to mix background music '%s': %s — using voiceover only.",
            music_file,
            exc,
        )
        return voiceover


def generate_audio(
    script: str,
    topic: str,
    music_volume_db: int = -10,
    tts_language: str = "en",
    voice_config: VoiceConfig | None = None,
    scene_texts: list | None = None,
    include_music: bool = True,
    music_path: str | None = None,
) -> tuple:
    """
    Generate voiceover (XTTS or gTTS) and optionally mix background music.

    Returns:
        (final_audio_path, voiceover_duration_seconds)
        or (path, duration, offsets, durations) when per-scene TTS succeeds.
    """
    os.makedirs(TEMP_AUDIO_DIR, exist_ok=True)
    voice_config = voice_config or VoiceConfig(language=tts_language)

    logger.info("Generating voiceover using provider: %s", voice_config.provider)

    # If a scene_texts list is provided, generate per-scene voice files and measure durations
    if scene_texts:
        indexed_items = list(enumerate(scene_texts))

        def _gen_one_voice(indexed_item) -> tuple[int, str | None]:
            idx, item = indexed_item
            if isinstance(item, str):
                text = item
            else:
                text = getattr(item, "text", str(item))
                idx = getattr(item, "index", idx)

            path = generate_scene_voice(
                text=text,
                scene_index=idx,
                output_dir=TEMP_AUDIO_DIR,
                config=voice_config,
                use_cache=True,
            )
            return idx, path

        results = run_parallel(_gen_one_voice, indexed_items, desc="Voice Generation")

        valid_results = [r for r in results if r is not None and isinstance(r, (tuple, list)) and len(r) == 2]
        idx_to_path = dict(valid_results)

        voice_paths = []
        for i, item in enumerate(scene_texts):
            if isinstance(item, str):
                voice_paths.append(idx_to_path.get(i, idx_to_path.get(0)))
            else:
                voice_paths.append(idx_to_path.get(getattr(item, "index", i)))

        if any(p is None for p in voice_paths):
            logger.warning(
                "One or more scene voice generations failed; falling back to full-script TTS"
            )
        else:
            segments = [AudioSegment.from_file(p) for p in voice_paths]
            durations_ms = [len(s) for s in segments]
            offsets_ms = []
            off = 0
            for d in durations_ms:
                offsets_ms.append(off)
                off += d

            combined = AudioSegment.empty()
            for s in segments:
                combined += s

            total_ms = len(combined)
            total_s = total_ms / 1000.0

            music_file = _resolve_music_file(
                script, include_music=include_music, music_path=music_path
            )
            mixed_audio = _overlay_music(combined, music_file, music_volume_db)
            if include_music and not music_file:
                logger.warning("No background music available; using voiceover only.")

            final_audio_path = os.path.join(TEMP_AUDIO_DIR, "final_audio.mp3")
            mixed_audio.export(final_audio_path, format="mp3")
            logger.info("Final audio exported to %s (%.1fs)", final_audio_path, total_s)

            return (
                final_audio_path,
                total_s,
                [o / 1000.0 for o in offsets_ms],
                [d / 1000.0 for d in durations_ms],
            )

    voiceover_path = generate_scene_voice(
        text=script,
        scene_index=0,
        output_dir=TEMP_AUDIO_DIR,
        config=voice_config,
        use_cache=True,
    )

    if not voiceover_path or not os.path.exists(voiceover_path):
        raise RuntimeError("Failed to generate voiceover audio.")

    voiceover = AudioSegment.from_file(voiceover_path)
    voiceover_duration = len(voiceover) / 1000

    music_file = _resolve_music_file(
        script, include_music=include_music, music_path=music_path
    )
    mixed_audio = _overlay_music(voiceover, music_file, music_volume_db)
    if include_music and not music_file:
        logger.warning("No background music available; using voiceover only.")

    final_audio_path = os.path.join(TEMP_AUDIO_DIR, "final_audio.mp3")
    mixed_audio.export(final_audio_path, format="mp3")
    logger.info("Final audio exported to %s (%.1fs)", final_audio_path, voiceover_duration)

    return final_audio_path, voiceover_duration
