import os

from moviepy.editor import (
    AudioFileClip,
    CompositeVideoClip,
    ImageClip,
    TextClip,
    concatenate_videoclips,
)

from core.constants import OUTPUT_SHORTS_DIR
from core.logger import get_logger
from services.audio.voice_generator import VoiceConfig
from services.media.audio_generator import generate_audio
from services.video.subtitles import create_positioned_textclip
from services.video.effects import zoom_in_effect

logger = get_logger(__name__)


def create_video(
    script: str,
    image_dir: str,
    topic: str,
    style_cfg: dict | None = None,      # ← NEW
    music_volume_db: int = -10,         # ← NEW
    tts_language: str = "en",           # ← NEW
    voice_config: VoiceConfig | None = None,
) -> str:
    """
    Assemble the final short video from scene images, text overlays, and audio.
    Shorts always include gTTS voiceover and background music stitched by the app.

    Returns the path to the output MP4 file.
    """
    os.makedirs(OUTPUT_SHORTS_DIR, exist_ok=True)
    output_path = os.path.join(OUTPUT_SHORTS_DIR, "short.mp4")

    style = style_cfg or {}
    # Split script into per-scene chunks so we can generate per-scene TTS and timings
    script_lines = script.split(". ")
    lines_per_scene = max(1, len(script_lines) // max(num_scenes := len([f for f in os.listdir(image_dir) if f.lower().endswith((".jpg", ".jpeg", ".png"))]), 1))

    scene_texts = []
    # build per-image scene text pieces
    images = sorted(
        f for f in os.listdir(image_dir)
        if f.lower().endswith((".jpg", ".jpeg", ".png"))
    )
    if not images:
        raise RuntimeError("No scene images found in: " + image_dir)

    for i in range(len(images)):
        start = i * lines_per_scene
        end = start + lines_per_scene if i < len(images) - 1 else len(script_lines)
        scene_texts.append(". ".join(script_lines[start:end]))

    # Request per-scene audio generation; function may return either
    # (audio_path, total_duration) or (audio_path, total_duration, offsets, durations)
    audio_result = generate_audio(
        script,
        topic,
        music_volume_db=music_volume_db,
        tts_language=tts_language,
        voice_config=voice_config,
        scene_texts=scene_texts,
    )

    # Unpack result with backward compatibility
    if isinstance(audio_result, (list, tuple)) and len(audio_result) == 4:
        audio_path, audio_duration, scene_offsets, scene_durations = audio_result
    else:
        audio_path, audio_duration = audio_result
        scene_offsets = None
        scene_durations = None

    # Build visual clips using per-scene measured durations when available
    zoom_ratio = style.get("zoom_ratio", 0.04)
    clips = []

    if scene_durations and len(scene_durations) == len(images):
        durations_iter = scene_durations
    else:
        # fallback to even split
        duration_per_scene = audio_duration / max(len(images), 1)
        durations_iter = [duration_per_scene] * len(images)

    for img_name, dur in zip(images, durations_iter):
        img_path = os.path.join(image_dir, img_name)
        clip = (
            ImageClip(img_path)
            .set_duration(dur)
            .resize(height=1920)
            .crop(x_center=540, width=1080, height=1920)
        )
        clip = zoom_in_effect(clip, zoom_ratio=zoom_ratio)
        clips.append(clip)

    video = concatenate_videoclips(clips, method="compose")

    # Create positioned text clips using measured offsets/durations when available
    txt_clips = []
    # We already have scene_texts list built above
    for i, scene_text in enumerate(scene_texts):
        start = scene_offsets[i] if scene_offsets and i < len(scene_offsets) else (i * duration_per_scene)
        dur = scene_durations[i] if scene_durations and i < len(scene_durations) else duration_per_scene

        txt = create_positioned_textclip(
            scene_text,
            video,
            style=style,
            start=start,
            duration=dur,
            max_width=680,
        )
        txt_clips.append(txt)

    audio_clip = AudioFileClip(audio_path)
    final_video = CompositeVideoClip([video] + txt_clips).set_audio(audio_clip)
    final_video = final_video.set_duration(audio_duration)

    logger.info("Rendering video to %s …", output_path)
    final_video.write_videofile(
        output_path,
        fps=30,
        codec="libx264",
        audio_codec="aac",
        threads=4,
        preset="ultrafast",
    )

    final_video.close()
    video.close()
    audio_clip.close()
    for c in clips + txt_clips:
        c.close()

    logger.info("Video created: %s", output_path)
    return output_path
