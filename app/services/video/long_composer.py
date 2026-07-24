"""Hybrid long-form video composition: silent model clips + images + gTTS/music."""

from __future__ import annotations

import os

from moviepy.editor import (
    AudioFileClip,
    CompositeVideoClip,
    ImageClip,
    VideoFileClip,
    concatenate_videoclips,
)

from core.constants import OUTPUT_LONG_DIR, TEMP_IMAGES_DIR
from core.logger import get_logger
from services.audio.voice_generator import VoiceConfig
from services.content.scene_builder import Scene
from services.media.audio_generator import generate_audio
from services.video.subtitles import build_timed_captions, create_positioned_textclip
from services.media.image_generator import create_fallback_images, generate_scene_images
from services.video.effects import zoom_in_effect
from services.video.openrouter_video_generator import generate_clips_for_scenes

logger = get_logger(__name__)


def _sync_scene_durations(scenes: list[Scene], audio_duration: float) -> None:
    total = sum(s.duration for s in scenes)
    if total <= 0:
        per = audio_duration / max(len(scenes), 1)
        for scene in scenes:
            scene.duration = per
        return
    ratio = audio_duration / total
    offset = 0.0
    for scene in scenes:
        scene.duration *= ratio
        scene.audio_start = offset
        offset += scene.duration


def _image_clip_from_path(path: str, duration: float, style_cfg: dict):
    zoom_ratio = style_cfg.get("zoom_ratio", 0.02)
    clip = (
        ImageClip(path)
        .set_duration(duration)
        .resize(height=1920)
        .crop(x_center=540, width=1080, height=1920)
    )
    return zoom_in_effect(clip, zoom_ratio=zoom_ratio)


def _video_clip_from_path(path: str, duration: float):
    clip = VideoFileClip(path).without_audio()
    if clip.duration > duration:
        clip = clip.subclip(0, duration)
    elif clip.duration < duration:
        loops = int(duration / max(clip.duration, 0.1)) + 1
        clip = concatenate_videoclips([clip] * loops, method="compose").subclip(0, duration)
    return clip.resize(height=1920).crop(x_center=540, width=1080, height=1920).set_duration(duration)


def create_long_video(
    script: str,
    topic: str,
    scenes: list[Scene],
    *,
    style_cfg: dict | None = None,
    music_volume_db: int = -8,
    tts_language: str = "en",
    voice_config: VoiceConfig | None = None,
    video_config: dict | None = None,
    image_dir: str | None = None,
    clips_dir: str | None = None,
    output_filename: str = "long.mp4",
    include_music: bool = True,
    music_path: str | None = None,
) -> str:
    """
    Compose a long-form video from hybrid scene assets:
    - image scenes: OpenRouter stills + Ken Burns
    - video scenes: silent OpenRouter model clips (generate_audio=false at source)
    Final output includes app-stitched voiceover and optional background music.
    """
    os.makedirs(OUTPUT_LONG_DIR, exist_ok=True)
    output_path = os.path.join(OUTPUT_LONG_DIR, output_filename)
    style = style_cfg or {}
    cfg = video_config or {}
    image_dir = image_dir or os.path.join(TEMP_IMAGES_DIR, "long")
    os.makedirs(image_dir, exist_ok=True)

    logger.info("Generating silent model video clips for %d video scenes …", sum(1 for s in scenes if s.media_type == "video"))
    clip_paths = generate_clips_for_scenes(scenes, clips_dir=clips_dir, config=cfg)

    logger.info("Generating still images for image scenes …")
    image_paths = generate_scene_images(scenes, image_dir)
    if not image_paths and not clip_paths:
        logger.warning("No media generated; creating fallback images.")
        create_fallback_images(image_dir, num_images=len(scenes))
        for scene in scenes:
            if scene.media_type == "image":
                fallback = os.path.join(image_dir, f"scene_{scene.index % 3}.jpg")
                if os.path.isfile(fallback):
                    image_paths[scene.index] = fallback

    # Request per-scene audio generation using the provided `scenes` list.
    # `generate_audio` will return either (path, total_duration) or
    # (path, total_duration, offsets, durations) when per-scene generation succeeds.
    audio_result = generate_audio(
        script,
        topic,
        music_volume_db=music_volume_db,
        tts_language=tts_language,
        voice_config=voice_config,
        scene_texts=scenes,
        include_music=include_music,
        music_path=music_path,
    )

    if isinstance(audio_result, (list, tuple)) and len(audio_result) == 4:
        audio_path, audio_duration, scene_offsets, scene_durations = audio_result
        # Apply measured durations/offsets to scenes
        for i, scene in enumerate(scenes):
            if i < len(scene_durations):
                scene.duration = scene_durations[i]
            if i < len(scene_offsets):
                scene.audio_start = scene_offsets[i]
    else:
        audio_path, audio_duration = audio_result
        scene_offsets = None
        scene_durations = None
        # Fallback: distribute durations proportionally to existing scene.duration values
        _sync_scene_durations(scenes, audio_duration)

    visual_clips = []
    for scene in scenes:
        duration = scene.duration
        if scene.index in clip_paths and os.path.isfile(clip_paths[scene.index]):
            visual_clips.append(_video_clip_from_path(clip_paths[scene.index], duration))
        elif scene.index in image_paths and os.path.isfile(image_paths[scene.index]):
            visual_clips.append(_image_clip_from_path(image_paths[scene.index], duration, style))
        else:
            fallback = os.path.join(image_dir, f"scene_{scene.index % 3}.jpg")
            if not os.path.isfile(fallback):
                create_fallback_images(image_dir, num_images=3)
            visual_clips.append(_image_clip_from_path(fallback, duration, style))

    video = concatenate_videoclips(visual_clips, method="compose")

    # Sentence-level captions timed within each scene's audio window
    scene_texts = [s.text for s in scenes]
    caption_offsets = [float(getattr(s, "audio_start", 0.0)) for s in scenes]
    caption_durations = [float(getattr(s, "duration", 0.0) or 0.0) for s in scenes]
    timed_captions = build_timed_captions(
        scene_texts,
        caption_offsets,
        caption_durations,
        audio_duration,
    )
    max_caption_w = style.get("max_text_width", 900)
    txt_clips = []
    for cap in timed_captions:
        txt = create_positioned_textclip(
            cap["text"],
            video,
            style=style,
            start=cap["start"],
            duration=cap["duration"],
            max_width=max_caption_w,
        )
        txt_clips.append(txt)

    audio_clip = AudioFileClip(audio_path)
    final_video = CompositeVideoClip([video] + txt_clips).set_audio(audio_clip)
    final_video = final_video.set_duration(audio_duration)

    fps = cfg.get("fps", 30)
    preset = cfg.get("preset", "medium")
    threads = cfg.get("threads", 4)

    logger.info("Rendering long video to %s …", output_path)
    final_video.write_videofile(
        output_path,
        fps=fps,
        codec="libx264",
        audio_codec="aac",
        threads=threads,
        preset=preset,
    )

    final_video.close()
    video.close()
    audio_clip.close()
    for c in visual_clips + txt_clips:
        c.close()

    logger.info("Long video created: %s", output_path)
    return output_path
