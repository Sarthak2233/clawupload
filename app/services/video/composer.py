"""Hybrid video composition: silent model clips + images + TTS/music.

Shared by Shorts (9:16) and Long-form (16:9 cinematic) pipelines.
Frame size and subtitle burning come from pipeline video_config.
"""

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
from services.media.image_generator import generate_scene_images
from services.video.effects import pan_effect, zoom_in_effect, zoom_out_effect
from services.video.frame_geometry import (
    cover_scale,
    resolve_frame_size,
    should_burn_subtitles,
)
from services.video.openrouter_video_generator import generate_clips_for_scenes

logger = get_logger(__name__)

__all__ = [
    "cover_scale",
    "create_video",
    "fit_clip_to_frame",
    "resolve_frame_size",
    "should_burn_subtitles",
]


def fit_clip_to_frame(clip, width: int, height: int):
    """Scale clip to cover the frame, then center-crop to exact width×height."""
    src_w, src_h = clip.size
    scale = cover_scale(float(src_w), float(src_h), float(width), float(height))
    resized = clip.resize(scale)
    return resized.crop(
        x_center=resized.w / 2,
        y_center=resized.h / 2,
        width=width,
        height=height,
    )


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


def _create_blank_frame_clip(duration: float, frame: tuple[int, int] = (1920, 1080)) -> ImageClip:
    """Create a solid black RGB (0,0,0) ImageClip of specified dimensions and duration."""
    import numpy as np
    width, height = frame
    black_frame = np.zeros((height, width, 3), dtype=np.uint8)
    return ImageClip(black_frame).set_duration(duration)


def _image_clip_from_path(
    path: str,
    duration: float,
    style_cfg: dict,
    frame: tuple[int, int],
    *,
    camera_movement: str | None = None,
):
    width, height = frame
    clip = ImageClip(path).set_duration(duration)
    clip = fit_clip_to_frame(clip, width, height)
    if style_cfg.get("director_camera_mode"):
        move = (camera_movement or "static").strip().lower()
        if move == "push_in":
            return zoom_in_effect(clip, zoom_ratio=float(style_cfg.get("director_zoom_ratio", 0.015)))
        if move == "pull_back":
            return zoom_out_effect(clip, zoom_ratio=float(style_cfg.get("director_zoom_ratio", 0.015)))
        if move in ("pan_left", "pan"):
            return pan_effect(clip, direction="left")
        if move == "pan_right":
            return pan_effect(clip, direction="right")
        # Default static for cinema: zero forced zoom or distortion
        return clip
    zoom_ratio = float(style_cfg.get("zoom_ratio", 0.02))
    if zoom_ratio <= 0.0:
        return clip
    return zoom_in_effect(clip, zoom_ratio=zoom_ratio)


def _video_clip_from_path(path: str, duration: float, frame: tuple[int, int]):
    width, height = frame
    clip = VideoFileClip(path).without_audio()
    if clip.duration > duration:
        clip = clip.subclip(0, duration)
    elif clip.duration < duration:
        loops = int(duration / max(clip.duration, 0.1)) + 1
        clip = concatenate_videoclips([clip] * loops, method="compose").subclip(0, duration)
    clip = fit_clip_to_frame(clip, width, height).set_duration(duration)
    return clip


def create_video(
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
    output_dir: str | None = None,
    output_filename: str = "long.mp4",
    include_music: bool = True,
    music_path: str | None = None,
    camera_movements: dict[int, str] | None = None,
    prebuilt_audio: tuple | None = None,
) -> str:
    """
    Compose a hybrid video from scene assets:
    - image scenes: OpenRouter stills + Ken Burns
    - video scenes: silent OpenRouter model clips (generate_audio=false at source)
    Final output includes app-stitched voiceover and optional background music.

    Frame size and burn_subtitles come from video_config (9:16 shorts / 16:9 long).
    """
    out_dir = output_dir or OUTPUT_LONG_DIR
    os.makedirs(out_dir, exist_ok=True)
    output_path = os.path.join(out_dir, output_filename)
    style = style_cfg or {}
    cfg = video_config or {}
    frame = resolve_frame_size(cfg)
    burn_subs = should_burn_subtitles(cfg)
    image_dir = image_dir or os.path.join(TEMP_IMAGES_DIR, "scenes")
    os.makedirs(image_dir, exist_ok=True)

    logger.info(
        "Frame %dx%d (burn_subtitles=%s)",
        frame[0],
        frame[1],
        burn_subs,
    )

    logger.info("Generating silent model video clips for %d video scenes …", sum(1 for s in scenes if s.media_type == "video"))
    clip_paths = generate_clips_for_scenes(scenes, clips_dir=clips_dir, config=cfg)

    logger.info("Generating still images for image scenes …")
    image_paths = generate_scene_images(scenes, image_dir)

    if prebuilt_audio is not None:
        audio_result = prebuilt_audio
    else:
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
        for i, scene in enumerate(scenes):
            if i < len(scene_durations):
                scene.duration = scene_durations[i]
            if i < len(scene_offsets):
                scene.audio_start = scene_offsets[i]
    else:
        audio_path, audio_duration = audio_result
        _sync_scene_durations(scenes, audio_duration)

    visual_clips = []
    for scene in scenes:
        duration = scene.duration
        clip_created = False
        if scene.index in clip_paths and os.path.isfile(clip_paths[scene.index]):
            try:
                visual_clips.append(_video_clip_from_path(clip_paths[scene.index], duration, frame))
                clip_created = True
            except Exception as exc:
                logger.warning("Failed to load video clip %s (%s); substituting black frame.", clip_paths[scene.index], exc)
        if not clip_created and scene.index in image_paths and os.path.isfile(image_paths[scene.index]):
            try:
                move = (camera_movements or {}).get(scene.index)
                visual_clips.append(
                    _image_clip_from_path(
                        image_paths[scene.index],
                        duration,
                        style,
                        frame,
                        camera_movement=move,
                    )
                )
                clip_created = True
            except Exception as exc:
                logger.warning("Failed to load image %s (%s); substituting black frame.", image_paths[scene.index], exc)
        if not clip_created:
            logger.warning("Missing visual asset for scene %d; substituting black frame.", scene.index)
            visual_clips.append(_create_blank_frame_clip(duration, frame))

    video = concatenate_videoclips(visual_clips, method="compose")

    txt_clips = []
    if burn_subs:
        scene_texts = [s.text for s in scenes]
        caption_offsets = [float(getattr(s, "audio_start", 0.0)) for s in scenes]
        caption_durations = [float(getattr(s, "duration", 0.0) or 0.0) for s in scenes]
        timed_captions = build_timed_captions(
            scene_texts,
            caption_offsets,
            caption_durations,
            audio_duration,
        )
        max_caption_w = style.get("max_text_width", min(900, int(frame[0] * 0.85)))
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
    else:
        logger.info("Burned-in subtitles disabled")

    audio_clip = AudioFileClip(audio_path)
    layers = [video] + txt_clips
    final_video = CompositeVideoClip(layers).set_audio(audio_clip)
    final_video = final_video.set_duration(audio_duration)

    fps = cfg.get("fps", 30)
    preset = cfg.get("preset", "medium")
    threads = cfg.get("threads", 4)

    logger.info("Rendering video to %s …", output_path)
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

    logger.info("Video created: %s", output_path)
    return output_path
