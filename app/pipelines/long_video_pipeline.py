import os

from core.config import (
    get_styles_config,
    get_playlist_for_niche,
    get_default_long_profile,
    get_all_long_niches,
)
from core.logger import get_logger
from pipelines.base_pipeline import BasePipeline
from services.content.scene_builder import build_scenes
from services.content.script_writer import (
    generate_topics,
    select_topic,
    write_long_script,
)
from services.audio.voice_generator import get_voice_config_from_pipeline
from services.content.script_store import save_script_to_temp
from services.video.composer import create_video
from services.youtube.uploader import upload_to_youtube, build_upload_metadata
from services.youtube.playlist_manager import organize_video
from services.content.youtube_title import (
    finalize_long_title,
    generate_long_youtube_title,
)
from services.studio_catalog.api import publish_catalog_session
from utils.checkpoint import (
    PipelineCheckpoint,
    load_checkpoint,
    save_checkpoint,
)

logger = get_logger(__name__)


class LongVideoPipeline(BasePipeline):
    """
    Long-form hybrid pipeline with niche-driven topic generation:
    
    Niche → Topic Generation → Script → Scenes → 
    (silent model video clips + images) → stitch + gTTS/music → YouTube.
    
    Topic flow:
    1. If CLAWUPLOAD_TOPIC is set, use it directly (editorial override)
    2. Otherwise, generate topics using topic_generator prompt for the niche
    3. Select topic based on playlist profile's strategy (first/random/ranked)
    """

    def __init__(
        self,
        config: dict,
        output_dir: str | None = None,
        target_niche: str | None = None,
        prompt_override: str | None = None,
    ):
        super().__init__(config)
        self.output_dir = output_dir
        self.target_niche = target_niche or os.getenv("CLAWUPLOAD_NICHE")
        self.prompt_override = prompt_override
        self._topic_from_queue = False

    def _resolve_playlist_profile(self, niche: str) -> dict:
        """Resolve playlist profile for the target niche."""
        profile = get_playlist_for_niche(niche)
        if profile:
            logger.info(
                "Using playlist profile: %s (niche=%s)",
                profile.get("name", "unknown"),
                niche,
            )
            return profile
        
        logger.info("No playlist profile for niche '%s', using defaults.", niche)
        return get_default_long_profile()

    def _determine_topic(self, playlist_profile: dict) -> str | None:
        """
        Determine the topic for this run.
        
        Priority:
        1. CLAWUPLOAD_TOPIC env var (explicit override)
        2. Generated from topic_generator using niche's topic_domains
        3. Pipeline config default_topic
        """
        explicit_topic = os.getenv("CLAWUPLOAD_TOPIC")
        if explicit_topic:
            logger.info("Using explicit topic from CLAWUPLOAD_TOPIC: %s", explicit_topic)
            self._topic_from_queue = False
            return explicit_topic

        niche_name = str(playlist_profile.get("niche") or self.target_niche or "philosophy").strip()
        try:
            from services.content.topic_store import next_unprocessed_long_topic

            queued = next_unprocessed_long_topic(
                niche_name,
                self.output_dir,
                channel=os.getenv("CLAWUPLOAD_CHANNEL_SCOPE") or None,
            )
            if queued:
                logger.info("Using queued long-form topic for niche=%s: %s", niche_name, queued)
                self._topic_from_queue = True
                return queued
        except Exception as exc:
            logger.warning("Could not read long-form topic queue for '%s': %s", niche_name, exc)

        self._topic_from_queue = False
        topic_domains = playlist_profile.get("topic_domains", [])
        if topic_domains:
            domain_str = ", ".join(topic_domains)
        else:
            domain_str = playlist_profile.get("niche", "philosophy")
        
        topic_count = playlist_profile.get("default_topic_count", 5)
        duration_minutes = playlist_profile.get("default_duration_minutes", 5)
        selection_strategy = playlist_profile.get("topic_selection_strategy", "first")
        
        logger.info(
            "Generating %d topics for domain(s): %s",
            topic_count,
            domain_str,
        )
        topics = generate_topics(domain_str, count=topic_count, duration_minutes=duration_minutes)
        
        if topics:
            logger.info("Generated topics:")
            for i, t in enumerate(topics, 1):
                logger.info("  %d. %s", i, t)
            
            selected = select_topic(topics, strategy=selection_strategy)
            logger.info("Selected topic (strategy=%s): %s", selection_strategy, selected)
            return selected
        
        fallback = self.config.get("default_topic", "Five mysteries science still cannot explain")
        logger.warning("No topics generated, using fallback: %s", fallback)
        return fallback

    def run(self) -> None:
        logger.info("=" * 50)
        logger.info("ClawUpload — Long-Form Hybrid Video Pipeline")
        logger.info("=" * 50)

        cp = load_checkpoint("long") or PipelineCheckpoint(pipeline_type="long")

        available_niches = get_all_long_niches()
        logger.info("Available niches: %s", available_niches)

        niche = self.target_niche or "philosophy"
        logger.info("Target niche: %s", niche)

        playlist_profile = self._resolve_playlist_profile(niche)
        style_name = playlist_profile.get("style", self.config.get("default_style", "documentary"))
        
        logger.info(
            "Routing to playlist: %s | style=%s | category=%s",
            playlist_profile.get("youtube_playlist", "default"),
            style_name,
            playlist_profile.get("category_id", "27"),
        )

        topic: str | None = None
        if cp.has_stage("topic_selected") and cp.topic:
            logger.info("RESUMING: Using checkpointed topic '%s'", cp.topic)
            topic = cp.topic
        else:
            topic = self._determine_topic(playlist_profile)
            if not topic:
                logger.error("Could not determine topic. Aborting.")
                return
            cp.topic = topic
            cp.mark_stage("topic_selected")
            save_checkpoint(cp)

        from services.observability.run_trace import bind_run_trace

        with (
            bind_run_trace(pipeline="long", channel=niche),
            publish_catalog_session(
                pipeline="long",
                profile="long_idea",
                topic=topic,
                aspect_ratio="16:9",
                niche=niche,
            ),
        ):
            self._run_after_topic(
                cp,
                topic,
                niche,
                playlist_profile,
                style_name,
            )

    def _run_after_topic(
        self,
        cp: PipelineCheckpoint,
        topic: str,
        niche: str,
        playlist_profile: dict,
        style_name: str,
    ) -> None:
        num_scenes = self.config.get("num_scenes", 22)
        video_clip_ratio = float(self.config.get("video_clip_ratio", 0.3))
        num_images = self.config.get("num_images")

        logger.info("Topic: %s", topic)
        logger.info(
            "Generating long script (%d scenes, %s images) …",
            num_scenes,
            num_images if num_images is not None else "ratio-based",
        )
        
        script: str | None = None
        if cp.has_stage("script_generated") and cp.script:
            logger.info("RESUMING: Using checkpointed script …")
            script = cp.script
        else:
            script = write_long_script(topic, num_scenes=num_scenes, prompt_override=self.prompt_override)
            if not script:
                logger.error("Long script generation failed. Aborting.")
                return
            cp.script = script
            cp.mark_stage("script_generated")
            save_checkpoint(cp)
            
        save_script_to_temp(script, pipeline="long")
        logger.info("Script: %d words", len(script.split()))

        style_cfg = get_styles_config().get(style_name, {})
        scenes = build_scenes(
            script,
            num_scenes,
            style=style_name,
            video_clip_ratio=video_clip_ratio,
            num_images=int(num_images) if num_images is not None else None,
            scene_duration_min=float(self.config.get("scene_duration_min", 6)),
            aspect_ratio="16:9 widescreen (cinematic)",
        )
        video_scenes = sum(1 for s in scenes if s.media_type == "video")
        image_scenes = sum(1 for s in scenes if s.media_type == "image")
        logger.info(
            "Built %d scenes (%d silent model clips, %d images)",
            len(scenes),
            video_scenes,
            image_scenes,
        )

        music_volume_db = self.config.get("music_volume_db", -8)
        tts_language = self.config.get("tts_language", "en")
        voice_config = get_voice_config_from_pipeline(self.config)
        include_music = bool(self.config.get("include_music", True))
        music_path = self.config.get("music_path")

        if cp.has_stage("video_created") and cp.video_path and os.path.exists(cp.video_path):
            logger.info("RESUMING: Using existing assembled video at %s", cp.video_path)
            video_path = cp.video_path
        else:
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
                output_filename="long.mp4",
            )
            cp.video_path = video_path
            cp.mark_stage("video_created")
            save_checkpoint(cp)
            
        logger.info("Video created: %s", video_path)

        generated_title = generate_long_youtube_title(
            script,
            topic=topic,
            niche=self.target_niche,
        )
        final_title = finalize_long_title(generated_title, topic, playlist_profile)
        upload_meta = build_upload_metadata(
            topic,
            script,
            playlist_profile,
            title_override=final_title,
        )
        logger.info("Uploading to YouTube …")
        logger.info("Title: %s", upload_meta["title"])
        logger.info("Category: %s | Tags: %s", upload_meta["category_id"], upload_meta["tags"][:5])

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
            logger.info("SUCCESS! https://youtube.com/watch?v=%s", video_id)
            
            target_playlist = playlist_profile.get("youtube_playlist")
            if target_playlist:
                logger.info("Organizing into playlist: %s", target_playlist)
                if organize_video(video_id, playlist_profile):
                    logger.info("Video added to playlist: %s", target_playlist)
                else:
                    logger.warning("Failed to add video to playlist: %s", target_playlist)
            
            if self._topic_from_queue:
                try:
                    from services.content.topic_store import mark_long_topic_processed

                    mark_long_topic_processed(
                        niche,
                        topic,
                        video_id=video_id,
                        output_dir=self.output_dir,
                        channel=os.getenv("CLAWUPLOAD_CHANNEL_SCOPE") or None,
                    )
                except Exception as exc:
                    logger.warning("Could not mark long-form topic processed: %s", exc)
            self.finalize_successful_run()
        else:
            logger.warning("Upload failed — video saved locally at %s", video_path)

        self.cleanup()
        logger.info("=" * 50)
        logger.info("Pipeline complete.")
        logger.info("=" * 50)
