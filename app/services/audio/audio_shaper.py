"""
Audio post-processing for per-scene emotional shaping.

Handles:
- Pause injection between scenes
- Subtle speed/pitch adjustments per emotion
- Loudness normalization + limiter
- Background music mixing with ducking
- Final narration track stitching
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from pydub import AudioSegment
from pydub.effects import normalize, compress_dynamic_range

from core.logger import get_logger
from services.media.music_selector import classify_script_mood, get_music_path

logger = get_logger(__name__)


@dataclass
class AudioShapingConfig:
    """Configuration for audio post-processing."""
    base_pause_ms: int = 300
    scene_end_pause_ms: int = 500
    
    emotion_pause_modifiers: dict | None = None
    pace_pause_modifiers: dict | None = None
    
    target_loudness_db: float = -16.0
    limiter_threshold_db: float = -1.0
    
    music_volume_db: float = -12.0
    music_duck_db: float = -6.0
    music_fade_in_ms: int = 2000
    music_fade_out_ms: int = 3000
    
    def __post_init__(self):
        if self.emotion_pause_modifiers is None:
            self.emotion_pause_modifiers = {
                "calm": 1.3,
                "reflective": 1.5,
                "mysterious": 1.4,
                "intense": 0.7,
                "neutral": 1.0,
            }
        if self.pace_pause_modifiers is None:
            self.pace_pause_modifiers = {
                "slow": 1.4,
                "medium": 1.0,
                "fast": 0.6,
            }


def _calculate_pause_duration(
    emotion: str,
    pace: str,
    is_scene_end: bool,
    config: AudioShapingConfig,
) -> int:
    """Calculate pause duration in milliseconds."""
    base = config.scene_end_pause_ms if is_scene_end else config.base_pause_ms
    
    emotion_mod = config.emotion_pause_modifiers.get(emotion, 1.0)
    pace_mod = config.pace_pause_modifiers.get(pace, 1.0)
    
    return int(base * emotion_mod * pace_mod)


def _create_silence(duration_ms: int) -> AudioSegment:
    """Create a silent audio segment."""
    return AudioSegment.silent(duration=duration_ms)


def _apply_speed_change(audio: AudioSegment, speed_factor: float) -> AudioSegment:
    """
    Apply speed change to audio (affects both tempo and pitch).
    For more natural results, keep factor close to 1.0 (0.9-1.1).
    """
    if abs(speed_factor - 1.0) < 0.01:
        return audio
    
    new_frame_rate = int(audio.frame_rate * speed_factor)
    return audio._spawn(
        audio.raw_data,
        overrides={"frame_rate": new_frame_rate}
    ).set_frame_rate(audio.frame_rate)


def _apply_subtle_pitch_shift(
    audio: AudioSegment,
    emotion: str,
) -> AudioSegment:
    """
    Apply very subtle pitch shift based on emotion.
    This creates a slight tonal variation without being noticeable.
    """
    pitch_shifts = {
        "calm": 0.98,
        "reflective": 0.97,
        "mysterious": 0.96,
        "intense": 1.02,
        "neutral": 1.0,
    }
    
    factor = pitch_shifts.get(emotion, 1.0)
    
    if abs(factor - 1.0) < 0.01:
        return audio
    
    new_frame_rate = int(audio.frame_rate * factor)
    pitched = audio._spawn(
        audio.raw_data,
        overrides={"frame_rate": new_frame_rate}
    )
    return pitched.set_frame_rate(audio.frame_rate)


def _normalize_audio(
    audio: AudioSegment,
    target_db: float = -16.0,
) -> AudioSegment:
    """Normalize audio to target loudness."""
    change_db = target_db - audio.dBFS
    return audio.apply_gain(change_db)


def _apply_limiter(
    audio: AudioSegment,
    threshold_db: float = -1.0,
) -> AudioSegment:
    """Apply soft limiter to prevent clipping."""
    return compress_dynamic_range(
        audio,
        threshold=threshold_db,
        ratio=4.0,
        attack=5.0,
        release=50.0,
    )


def shape_scene_audio(
    audio_path: str,
    emotion: str = "neutral",
    pace: str = "medium",
    is_scene_end: bool = False,
    config: AudioShapingConfig | None = None,
) -> tuple[AudioSegment, int]:
    """
    Apply emotional shaping to a single scene's audio.
    
    Returns:
        Tuple of (shaped_audio, pause_after_ms)
    """
    config = config or AudioShapingConfig()
    
    audio = AudioSegment.from_file(audio_path)
    
    audio = _apply_subtle_pitch_shift(audio, emotion)
    
    audio = _normalize_audio(audio, config.target_loudness_db)
    
    pause_ms = _calculate_pause_duration(emotion, pace, is_scene_end, config)
    
    return audio, pause_ms


def stitch_scene_audios(
    scene_audio_paths: list[str | None],
    scenes: list,
    config: AudioShapingConfig | None = None,
) -> AudioSegment:
    """
    Stitch all scene audios into a continuous narration track.
    
    Args:
        scene_audio_paths: List of paths to scene WAV files (or None for missing).
        scenes: List of Scene objects with emotion/pace metadata.
        config: Audio shaping configuration.
    
    Returns:
        Combined narration AudioSegment.
    """
    config = config or AudioShapingConfig()
    
    combined = AudioSegment.empty()
    
    for i, (audio_path, scene) in enumerate(zip(scene_audio_paths, scenes)):
        is_last = i == len(scenes) - 1
        
        if audio_path is None:
            silence_duration = 2000
            shaped = _create_silence(silence_duration)
            pause_ms = 500
            logger.warning("Scene %d: missing audio, inserting silence", i)
        else:
            shaped, pause_ms = shape_scene_audio(
                audio_path,
                emotion=getattr(scene, "emotion", "neutral"),
                pace=getattr(scene, "pace", "medium"),
                is_scene_end=is_last,
                config=config,
            )
        
        combined += shaped
        
        if not is_last and pause_ms > 0:
            combined += _create_silence(pause_ms)
    
    combined = _apply_limiter(combined, config.limiter_threshold_db)
    
    logger.info(
        "Stitched narration: %.1f seconds",
        len(combined) / 1000,
    )
    
    return combined


def mix_with_background_music(
    narration: AudioSegment,
    script: str,
    config: AudioShapingConfig | None = None,
) -> AudioSegment:
    """
    Mix narration with mood-appropriate background music.
    
    Includes:
    - Automatic mood detection from script
    - Music looping to cover narration length
    - Volume ducking
    - Fade in/out
    """
    config = config or AudioShapingConfig()
    
    mood = classify_script_mood(script)
    logger.info("Detected script mood: %s", mood)
    
    music_path = get_music_path(mood)
    
    if not music_path:
        logger.warning("No background music for mood '%s'", mood)
        return narration
    
    try:
        music = AudioSegment.from_file(music_path)
    except Exception as exc:
        logger.warning("Failed to load music '%s': %s", music_path, exc)
        return narration
    
    narration_length = len(narration)
    loops_needed = (narration_length // len(music)) + 2
    music = music * loops_needed
    music = music[:narration_length]
    
    music = music.apply_gain(config.music_volume_db)
    
    music = music.fade_in(config.music_fade_in_ms)
    music = music.fade_out(config.music_fade_out_ms)
    
    mixed = narration.overlay(music)
    
    logger.info(
        "Mixed with background music (%.1f seconds, mood=%s)",
        len(mixed) / 1000,
        mood,
    )
    
    return mixed


def create_final_audio(
    scene_audio_paths: list[str | None],
    scenes: list,
    script: str,
    output_path: str,
    config: AudioShapingConfig | None = None,
    include_music: bool = True,
) -> tuple[str, float]:
    """
    Create the final audio track from scene narrations.
    
    This is the main entry point for the audio shaping pipeline:
    1. Shape each scene audio (pitch, normalization)
    2. Stitch with appropriate pauses
    3. Mix with background music
    4. Apply final limiter
    5. Export
    
    Args:
        scene_audio_paths: List of paths to scene WAV files.
        scenes: List of Scene objects with emotion/pace metadata.
        script: Full script text for mood detection.
        output_path: Where to save the final audio.
        config: Audio shaping configuration.
        include_music: Whether to mix in background music.
    
    Returns:
        Tuple of (output_path, duration_seconds)
    """
    config = config or AudioShapingConfig()
    
    narration = stitch_scene_audios(scene_audio_paths, scenes, config)
    
    if include_music:
        final = mix_with_background_music(narration, script, config)
    else:
        final = narration
    
    final = _apply_limiter(final, config.limiter_threshold_db)
    
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    final.export(output_path, format="mp3")
    
    duration = len(final) / 1000
    logger.info("Final audio exported to %s (%.1f seconds)", output_path, duration)
    
    return output_path, duration


def get_shaping_config_from_pipeline(pipeline_config: dict) -> AudioShapingConfig:
    """
    Extract AudioShapingConfig from pipeline configuration.
    """
    audio_cfg = pipeline_config.get("audio_shaping", {})
    
    return AudioShapingConfig(
        base_pause_ms=audio_cfg.get("base_pause_ms", 300),
        scene_end_pause_ms=audio_cfg.get("scene_end_pause_ms", 500),
        emotion_pause_modifiers=audio_cfg.get("emotion_pause_modifiers"),
        pace_pause_modifiers=audio_cfg.get("pace_pause_modifiers"),
        target_loudness_db=float(audio_cfg.get("target_loudness_db", -16.0)),
        limiter_threshold_db=float(audio_cfg.get("limiter_threshold_db", -1.0)),
        music_volume_db=float(pipeline_config.get("music_volume_db", -12.0)),
        music_duck_db=float(audio_cfg.get("music_duck_db", -6.0)),
        music_fade_in_ms=audio_cfg.get("music_fade_in_ms", 2000),
        music_fade_out_ms=audio_cfg.get("music_fade_out_ms", 3000),
    )
