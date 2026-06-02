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
    audio_path, audio_duration = generate_audio(
        script, 
        topic, 
        music_volume_db=music_volume_db, 
        tts_language=tts_language,
        voice_config=voice_config,
    )

    images = sorted(
        f for f in os.listdir(image_dir)
        if f.lower().endswith((".jpg", ".jpeg", ".png"))
    )
    if not images:
        raise RuntimeError("No scene images found in: " + image_dir)

    num_scenes = len(images)
    duration_per_scene = audio_duration / num_scenes

    clips = []
    zoom_ratio = style.get("zoom_ratio", 0.04)

    for img_name in images:
        img_path = os.path.join(image_dir, img_name)
        clip = (
            ImageClip(img_path)
            .set_duration(duration_per_scene)
            .resize(height=1920)
            .crop(x_center=540, width=1080, height=1920)
        )
        clip = zoom_in_effect(clip, zoom_ratio=zoom_ratio)
        clips.append(clip)

    video = concatenate_videoclips(clips, method="compose")

    script_lines = script.split(". ")
    lines_per_scene = max(1, len(script_lines) // num_scenes)

    txt_clips = []
    for i in range(num_scenes):
        start = i * lines_per_scene
        end = start + lines_per_scene if i < num_scenes - 1 else len(script_lines)
        scene_text = ". ".join(script_lines[start:end])

        txt_clip = (
            TextClip(
                scene_text,
                fontsize=style.get("font_size", 20),
                color=style.get("font_color", "white"),
                stroke_color=style.get("stroke_color", "black"),
                stroke_width=style.get("stroke_width", 2),
                size=(680, None),
                method="caption",
                font=style.get("font", "DejaVu-Sans"),
            )
            .set_position(("bottom", style.get("text_position", "center")))
            .set_start(i * duration_per_scene)
            .set_duration(duration_per_scene)
        )
        txt_clips.append(txt_clip)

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
