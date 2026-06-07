import os

from pydub import AudioSegment

from core.constants import TEMP_AUDIO_DIR
from core.logger import get_logger
from services.audio.voice_generator import (
    VoiceConfig,
    generate_scene_voice,
)
from services.media.music_selector import classify_script_mood, get_music_path

logger = get_logger(__name__)


def generate_audio(
    script: str,
    topic: str,
    music_volume_db: int = -10,
    tts_language: str = "en",
    voice_config: VoiceConfig | None = None,
    scene_texts: list | None = None,
) -> tuple:
    """
    Generate voiceover (XTTS or gTTS) and mix it with mood-selected background music.

    Returns:
        (final_audio_path, voiceover_duration_seconds)
    """
    os.makedirs(TEMP_AUDIO_DIR, exist_ok=True)
    voice_config = voice_config or VoiceConfig(language=tts_language)

    logger.info("Generating voiceover using provider: %s", voice_config.provider)

    # If a scene_texts list is provided, generate per-scene voice files and measure durations
    if scene_texts:
        # scene_texts may be a list of strings or objects with .text and .index
        voice_paths: list[str | None] = []
        for idx, item in enumerate(scene_texts):
            if isinstance(item, str):
                text = item
                scene_index = idx
            else:
                text = getattr(item, "text", str(item))
                scene_index = getattr(item, "index", idx)

            path = generate_scene_voice(
                text=text,
                scene_index=scene_index,
                output_dir=TEMP_AUDIO_DIR,
                config=voice_config,
                use_cache=True,
            )
            voice_paths.append(path)

        # If any scene failed to generate, fall back to whole-script generation
        if any(p is None for p in voice_paths):
            logger.warning(
                "One or more scene voice generations failed; falling back to full-script TTS"
            )
            # fallthrough to whole-script path below
        else:
            # Measure each segment and build offsets/durations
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

            mood = classify_script_mood(script)
            logger.info("Determined script mood: %s", mood)

            music_file = get_music_path(mood)
            mixed_audio = combined

            if music_file:
                logger.info("Using background music: %s", music_file)
                try:
                    music = AudioSegment.from_file(music_file)
                    loops_needed = int(total_ms / len(music)) + 1
                    music = music * loops_needed
                    music = music[: total_ms]
                    music = music.fade_in(2000).fade_out(2000)
                    mixed_audio = combined.overlay(music + music_volume_db)
                except Exception as exc:
                    logger.warning(
                        "Failed to mix background music '%s': %s — using voiceover only.", music_file, exc
                    )
            else:
                logger.warning("No background music found for mood '%s'; using voiceover only.", mood)

            final_audio_path = os.path.join(TEMP_AUDIO_DIR, "final_audio.mp3")
            mixed_audio.export(final_audio_path, format="mp3")
            logger.info("Final audio exported to %s (%.1fs)", final_audio_path, total_s)

            # Return final path, total duration (s), offsets (s), per-scene durations (s)
            return (
                final_audio_path,
                total_s,
                [o / 1000.0 for o in offsets_ms],
                [d / 1000.0 for d in durations_ms],
            )

    # Default behavior: generate a single voice file for the whole script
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
    voiceover_duration = len(voiceover) / 1000  # seconds

    mood = classify_script_mood(script)
    logger.info("Determined script mood: %s", mood)

    music_file = get_music_path(mood)
    mixed_audio = voiceover

    if music_file:
        logger.info("Using background music: %s", music_file)
        try:
            music = AudioSegment.from_file(music_file)
            # Loop music to cover the full voiceover length
            loops_needed = int(voiceover_duration * 1000 / len(music)) + 1
            music = music * loops_needed
            music = music[: len(voiceover)]
            music = music.fade_in(2000).fade_out(2000)
            mixed_audio = voiceover.overlay(music + music_volume_db)
        except Exception as exc:
            logger.warning("Failed to mix background music '%s': %s — using voiceover only.", music_file, exc)
    else:
        logger.warning("No background music found for mood '%s'; using voiceover only.", mood)

    final_audio_path = os.path.join(TEMP_AUDIO_DIR, "final_audio.mp3")
    mixed_audio.export(final_audio_path, format="mp3")
    logger.info("Final audio exported to %s (%.1fs)", final_audio_path, voiceover_duration)

    return final_audio_path, voiceover_duration
