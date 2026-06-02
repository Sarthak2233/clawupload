import os

from pydub import AudioSegment

from core.constants import TEMP_AUDIO_DIR
from core.logger import get_logger
from services.audio.voice_generator import VoiceConfig, generate_scene_voice
from services.media.music_selector import classify_script_mood, get_music_path

logger = get_logger(__name__)


def generate_audio(
    script: str,
    topic: str,
    music_volume_db: int = -10,
    tts_language: str = "en",
    voice_config: VoiceConfig | None = None,
) -> tuple[str, float]:
    """
    Generate voiceover (XTTS or gTTS) and mix it with mood-selected background music.

    Returns:
        (final_audio_path, voiceover_duration_seconds)
    """
    os.makedirs(TEMP_AUDIO_DIR, exist_ok=True)
    voice_config = voice_config or VoiceConfig(language=tts_language)

    logger.info("Generating voiceover using provider: %s", voice_config.provider)
    
    # We treat the whole script as one 'scene' (index 0) for the base generator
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
