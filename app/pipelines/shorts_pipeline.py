import os

from core.config import (
    get_styles_config,
    get_playlist_for_channel,
    get_default_shorts_profile,
)
from core.constants import OUTPUT_SHORTS_DIR
from core.logger import get_logger
from pipelines.base_pipeline import BasePipeline
from services.content.script_writer import write_short_script
from services.content.scene_builder import build_scenes
from services.content.topic_store import (
    canonicalize_channel,
    mark_topic_processed,
    next_unprocessed_topic,
    topic_hash,
)
from services.audio.voice_generator import get_voice_config_from_pipeline
from services.content.script_store import save_script_to_temp
from services.video.composer import create_video
from services.youtube.playlist_manager import organize_video
from services.youtube.uploader import upload_to_youtube, build_upload_metadata

from services.studio_catalog.api import publish_catalog_session
from utils.checkpoint import (
    PipelineCheckpoint,
    load_checkpoint,
    save_checkpoint,
)

logger = get_logger(__name__)


class ShortsPipeline(BasePipeline):
    """
    Topic-file / prompt → Script → Scenes (hybrid image+video) → Compose 9:16 → Upload.

    Channel-keyed topics come from topics/shorts_<CHANNEL>.txt when from_file=True,
    or from an explicit topic_override / CLAWUPLOAD_TOPIC for single-video runs.
    """

    def __init__(
        self,
        config: dict,
        output_dir: str | None = None,
        target_channel: str | None = None,
        prompt_override: str | None = None,
        topic_override: str | None = None,
        from_file: bool = False,
    ):
        super().__init__(config)
        self.output_dir = output_dir
        self.target_channel = canonicalize_channel(
            target_channel
            or os.getenv("CLAWUPLOAD_ACTIVE_CHANNEL")
            or "GENERAL"
        )
        self.prompt_override = prompt_override
        self.topic_override = topic_override or os.getenv("CLAWUPLOAD_TOPIC")
        self.from_file = from_file or bool(os.getenv("CLAWUPLOAD_FROM_FILE", ""))

    def _resolve_playlist_profile(self, channel: str) -> dict:
        profile = get_playlist_for_channel(channel)
        if profile:
            logger.info(
                "Using playlist profile: %s (channel=%s)",
                profile.get("name", "unknown"),
                channel,
            )
            return profile
        logger.info("No playlist profile for channel '%s', using defaults.", channel)
        return get_default_shorts_profile()

    def _determine_topic(self) -> str | None:
        if self.topic_override and str(self.topic_override).strip():
            logger.info("Using explicit topic override: %s", self.topic_override)
            return str(self.topic_override).strip()
        if self.from_file or not self.topic_override:
            topic = next_unprocessed_topic(self.target_channel, self.output_dir)
            if topic:
                logger.info("Next unprocessed topic for %s: %s", self.target_channel, topic)
                return topic
            logger.error(
                "No unprocessed topics for channel %s. Add lines to topics/shorts_%s.txt",
                self.target_channel,
                self.target_channel,
            )
            return None
        return None

    def run(self) -> None:
        logger.info("=" * 50)
        logger.info("ClawUpload — Shorts Idea Pipeline (9:16 hybrid)")
        logger.info("=" * 50)

        cp = load_checkpoint("shorts") or PipelineCheckpoint(pipeline_type="shorts")
        channel = self.target_channel
        logger.info("Target channel: %s", channel)

        playlist_profile = self._resolve_playlist_profile(channel)
        style_name = playlist_profile.get(
            "style", self.config.get("default_style", "viral_fast")
        )
        max_duration = float(
            self.config.get("max_duration_seconds", 180)
        )
        cp.max_duration_seconds = max_duration

        topic: str | None = None
        if cp.has_stage("topic_selected") and cp.topic:
            logger.info("RESUMING: Using checkpointed topic '%s'", cp.topic)
            topic = cp.topic
            channel = cp.channel or channel
        else:
            topic = self._determine_topic()
            if not topic:
                return
            cp.topic = topic
            cp.channel = channel
            cp.topic_hash = topic_hash(topic)
            cp.mark_stage("topic_selected")
            save_checkpoint(cp)

        from services.observability.run_trace import bind_run_trace

        with (
            bind_run_trace(pipeline="shorts", channel=channel),
            publish_catalog_session(
                pipeline="shorts",
                profile="shorts_idea",
                topic=topic,
                aspect_ratio="9:16",
                channel=channel,
            ),
        ):
            self._run_after_topic(
                cp,
                topic,
                channel,
                playlist_profile,
                style_name,
                max_duration,
            )

    def _run_after_topic(
        self,
        cp: PipelineCheckpoint,
        topic: str,
        channel: str,
        playlist_profile: dict,
        style_name: str,
        max_duration: float,
    ) -> None:
        num_scenes = int(
            self.config.get("num_scenes")
            or self.config.get("default_num_scenes", 6)
        )
        num_images = self.config.get("num_images")
        if num_images is None:
            num_images = self.config.get("default_num_images", 4)
        num_images = int(num_images)
        video_clip_ratio = float(self.config.get("video_clip_ratio", 0.0))
        if num_scenes > 0 and num_images <= num_scenes:
            video_clip_ratio = (num_scenes - num_images) / float(num_scenes)

        logger.info(
            "Topic: %s | scenes=%d images=%d video_clips=%d max=%ss",
            topic,
            num_scenes,
            num_images,
            num_scenes - num_images,
            int(max_duration),
        )

        script: str | None = None
        if cp.has_stage("script_generated") and cp.script:
            logger.info("RESUMING: Using checkpointed script …")
            script = cp.script
        else:
            logger.info("Generating Shorts idea script …")
            script = write_short_script(
                topic,
                channel_niche=channel,
                max_seconds=int(max_duration),
                prompt_override=self.prompt_override,
            )
            if not script:
                logger.error("Short script generation failed. Aborting.")
                return
            cp.script = script
            cp.mark_stage("script_generated")
            save_checkpoint(cp)

        save_script_to_temp(script, pipeline="shorts")
        logger.info("Script: %s …", script[:100])

        style_cfg = get_styles_config().get(style_name, {})
        scenes = build_scenes(
            script,
            num_scenes,
            style=style_name,
            video_clip_ratio=video_clip_ratio,
            num_images=num_images,
            scene_duration_min=float(self.config.get("scene_duration_min", 3)),
            aspect_ratio="9:16 (vertical)",
        )
        logger.info(
            "Built %d scenes (%d image / %d video)",
            len(scenes),
            sum(1 for s in scenes if s.media_type == "image"),
            sum(1 for s in scenes if s.media_type == "video"),
        )

        music_volume_db = self.config.get("music_volume_db", -10)
        tts_language = self.config.get("tts_language", "en")
        voice_config = get_voice_config_from_pipeline(self.config)
        include_music = bool(self.config.get("include_music", True))
        music_path = self.config.get("music_path")

        if cp.has_stage("video_created") and cp.video_path and os.path.exists(cp.video_path):
            logger.info("RESUMING: Using existing assembled video at %s", cp.video_path)
            video_path = cp.video_path
        else:
            logger.info("Assembling 9:16 Shorts video …")
            video_path = create_video(
                script,
                topic,
                scenes,
                style_cfg=style_cfg,
                music_volume_db=music_volume_db,
                tts_language=tts_language,
                voice_config=voice_config,
                video_config=self.config,
                include_music=include_music,
                music_path=music_path,
                output_dir=OUTPUT_SHORTS_DIR,
                output_filename="short.mp4",
                image_dir=os.path.join("temp", "images", "shorts"),
            )
            try:
                import subprocess
                probe = subprocess.run(
                    [
                        "ffprobe", "-v", "error", "-show_entries", "format=duration",
                        "-of", "default=noprint_wrappers=1:nokey=1", video_path,
                    ],
                    capture_output=True,
                    text=True,
                    timeout=30,
                )
                if probe.returncode == 0 and probe.stdout.strip():
                    audio_duration = float(probe.stdout.strip())
                    if audio_duration > max_duration:
                        logger.error(
                            "Short exceeded %ss cap (%.1fs); aborting upload.",
                            max_duration,
                            audio_duration,
                        )
                        return
            except Exception as exc:
                logger.warning("Could not verify duration for %s: %s", video_path, exc)

            cp.video_path = video_path
            cp.mark_stage("video_created")
            save_checkpoint(cp)

        logger.info("Video created: %s", video_path)

        upload_meta = build_upload_metadata(topic, script, playlist_profile)
        logger.info("Uploading to YouTube …")
        logger.info("Title: %s", upload_meta["title"])

        video_id = cp.video_id if cp.has_stage("uploaded") else None
        if not video_id:
            try:
                video_id = upload_to_youtube(
                    video_path,
                    upload_meta["title"],
                    upload_meta["description"],
                    tags=upload_meta["tags"],
                    category_id=upload_meta["category_id"],
                )
                if video_id:
                    cp.video_id = video_id
                    cp.mark_stage("uploaded")
                    save_checkpoint(cp)
            except Exception as exc:
                logger.error("YouTube upload failed: %s", exc)

        if video_id:
            mark_topic_processed(channel, topic, video_id=video_id, output_dir=self.output_dir)
            logger.info("SUCCESS! https://youtube.com/shorts/%s", video_id)

            target_playlist = playlist_profile.get("youtube_playlist")
            if target_playlist:
                logger.info("Organizing into playlist: %s", target_playlist)
                if organize_video(video_id, playlist_profile):
                    logger.info("Video added to playlist: %s", target_playlist)
                else:
                    logger.warning("Failed to add video to playlist: %s", target_playlist)

            self.finalize_successful_run()
            self.cleanup()
        else:
            logger.warning("Upload failed — video saved locally at %s", video_path)

        logger.info("=" * 50)
        logger.info("Pipeline complete.")
        logger.info("=" * 50)
