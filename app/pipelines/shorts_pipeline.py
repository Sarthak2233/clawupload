import datetime
import os
import random

from core.config import (
    get_styles_config,
    get_playlist_for_domain,
    get_default_shorts_profile,
    get_all_shorts_domains,
)
from core.logger import get_logger
from pipelines.base_pipeline import BasePipeline
from services.content.rss_service import refresh_active_article_queue
from services.content.script_writer import generate_digest_script, generate_non_rss_script
from services.media.image_generator import generate_images, images_ready
from services.storage.metadata_store import (
    all_uploaded,
    append_multiple_processed_topics,
    ensure_storage_paths,
    get_unuploaded_domains,
    has_unuploaded,
    load_articles_df,
    load_topic_history_df,
    mark_multiple_uploaded,
    save_articles_df,
    save_topic_history_df,
    select_all_unuploaded_by_domain,
)
from services.audio.voice_generator import get_voice_config_from_pipeline
from services.content.script_store import save_script_to_temp
from services.video.assembler import create_video
from services.youtube.playlist_manager import organize_video
from services.youtube.uploader import upload_to_youtube, build_upload_metadata

from utils.checkpoint import (
    PipelineCheckpoint,
    load_checkpoint,
    save_checkpoint,
)

logger = get_logger(__name__)


class ShortsPipeline(BasePipeline):
    """
    RSS → Script → Images → Audio → Video → YouTube upload.
    
    Now with domain-based playlist routing:
    - Articles are filtered/selected by domain
    - Upload metadata (title, description, tags, category) comes from playlist profile
    - Each domain maps to its configured YouTube playlist
    """

    def __init__(
        self,
        config: dict,
        output_dir: str | None = None,
        target_domain: str | None = None,
        prompt_override: str | None = None,
    ):
        super().__init__(config)
        self.output_dir = output_dir
        self.target_domain = target_domain or os.getenv("CLAWUPLOAD_DOMAIN")
        self.prompt_override = prompt_override
        self.content_type = os.getenv("CLAWUPLOAD_SHORTS_CONTENT_TYPE", "rss_digest")
        self.content_style = os.getenv("CLAWUPLOAD_SHORTS_CONTENT_STYLE", "general")

    def _select_domain_digest_articles(self, articles_df, topic_history_df):
        """
        Select all unuploaded articles for a specific domain.
        If no target domain is provided, picks a random unuploaded domain.
        """
        if articles_df.empty or all_uploaded(articles_df) or not has_unuploaded(articles_df):
            logger.info("Active queue exhausted — fetching fresh trending articles.")
            articles_df, topic_history_df = refresh_active_article_queue(self.output_dir)

        domains = get_unuploaded_domains(articles_df)
        if not domains:
            return [], "", articles_df, topic_history_df

        target = self.target_domain
        if not target or target not in domains:
            target = random.choice(domains)
            logger.info("Selected domain for digest: %s", target)

        selected_articles = select_all_unuploaded_by_domain(articles_df, target)
        return selected_articles, target, articles_df, topic_history_df

    def _resolve_playlist_profile(self, domain: str) -> dict:
        """Resolve playlist profile for the article's domain."""
        profile = get_playlist_for_domain(domain)
        if profile:
            logger.info(
                "Using playlist profile: %s (domain=%s)",
                profile.get("name", "unknown"),
                domain,
            )
            return profile
        
        logger.info("No playlist profile for domain '%s', using defaults.", domain)
        return get_default_shorts_profile()

    def run(self) -> None:
        logger.info("=" * 50)
        logger.info("ClawUpload — Auto YouTube Shorts Pipeline")
        logger.info("=" * 50)

        articles_path, topics_path = ensure_storage_paths(self.output_dir)
        logger.info("Storage: articles=%s  topics=%s", articles_path, topics_path)

        articles_df = load_articles_df(self.output_dir)
        topic_history_df = load_topic_history_df(self.output_dir)

        # Check if an existing run checkpoint can be resumed
        cp = load_checkpoint("shorts") or PipelineCheckpoint(pipeline_type="shorts")

        available_domains = get_unuploaded_domains(articles_df)
        logger.info("Available domains with unuploaded articles: %s", available_domains)

        if self.target_domain:
            logger.info("Target domain filter: %s", self.target_domain)

        # 1. Select articles or topic based on content_type
        if self.content_type == "non_rss":
            domain = self.target_domain or os.getenv("CLAWUPLOAD_ACTIVE_CHANNEL") or "general"
            topic = self.config.get("topic") or os.getenv("CLAWUPLOAD_TOPIC") or f"Trending {domain.capitalize()} {self.content_style.capitalize()}"
            selected_articles = []
            logger.info("Running Non-RSS Prompt mode: domain='%s' style='%s'", domain, self.content_style)
        elif cp.has_stage("articles_selected") and cp.domain and cp.article_ids:
            logger.info("RESUMING: Using %d checkpointed articles for domain '%s'", len(cp.article_ids), cp.domain)
            domain = cp.domain
            topic = cp.topic
            id_set = set(cp.article_ids)
            if not articles_df.empty and "article_id" in articles_df.columns:
                matched = articles_df[articles_df["article_id"].isin(id_set)]
                selected_articles = matched.to_dict(orient="records")
            else:
                selected_articles = []
            if not selected_articles:
                selected_articles = [
                    {"article_id": aid, "topic_key": "", "title": "", "summary": ""}
                    for aid in cp.article_ids
                ]
        else:
            logger.info("Selecting domain digest articles from queue …")
            selected_articles, domain, articles_df, topic_history_df = self._select_domain_digest_articles(
                articles_df, topic_history_df
            )
            if not selected_articles:
                logger.error("No eligible articles available after refresh. Aborting.")
                return

            topic = f"{domain.capitalize()} Rapid-Fire News Digest — {datetime.date.today().isoformat()}"
            
            cp.topic = topic
            cp.domain = domain
            cp.article_ids = [a.get("article_id") for a in selected_articles if a.get("article_id")]
            cp.mark_stage("articles_selected")
            save_checkpoint(cp)

            logger.info(
                "Selected %d articles for rapid-fire digest domain='%s'",
                len(selected_articles),
                domain,
            )

        # 2. Resolve playlist profile for this domain
        playlist_profile = self._resolve_playlist_profile(domain)
        style_name = playlist_profile.get("style", self.config.get("default_style", "viral_fast"))
        
        logger.info(
            "Routing to playlist: %s | style=%s | category=%s",
            playlist_profile.get("youtube_playlist", "default"),
            style_name,
            playlist_profile.get("category_id", "24"),
        )

        # 3. Generate script
        if cp.has_stage("script_generated") and cp.script:
            logger.info("RESUMING: Using checkpointed script …")
            script = cp.script
        elif self.content_type == "non_rss":
            logger.info("Generating non-RSS prompt-driven script …")
            script = generate_non_rss_script(
                channel_niche=domain,
                topic=topic,
                content_style=self.content_style,
                prompt_override=self.prompt_override,
            )
            if not script:
                logger.error("Non-RSS script generation failed. Aborting.")
                return
        else:
            logger.info("Generating rapid-fire digest script …")
            script = generate_digest_script(domain, selected_articles, prompt_override=self.prompt_override)
            if not script:
                logger.error("Script generation failed. Aborting.")
                return
            cp.script = script
            cp.mark_stage("script_generated")
            save_checkpoint(cp)

        save_script_to_temp(script, pipeline="shorts")
        logger.info("Script: %s …", script[:100])

        # 4. Generate images (temp/images are resume assets — do not register for cleanup)
        num_images = self.config.get("num_images", 4)
        image_dir = None
        if cp.has_stage("images_generated"):
            if images_ready(cp.image_dir, num_images):
                existing_imgs = [
                    f
                    for f in os.listdir(cp.image_dir)
                    if f.lower().endswith((".jpg", ".jpeg", ".png"))
                ]
                logger.info(
                    "RESUMING: Reusing %d scene images from %s",
                    len(existing_imgs),
                    cp.image_dir,
                )
                image_dir = cp.image_dir
            else:
                logger.warning(
                    "Checkpoint images missing on disk; regenerating"
                )
                if "images_generated" in cp.completed_stages:
                    cp.completed_stages.remove("images_generated")

        if not image_dir:
            logger.info("Generating scene images …")
            image_dir = generate_images(script, topic, num_images=num_images)
            cp.image_dir = image_dir
            cp.mark_stage("images_generated")
            save_checkpoint(cp)

        logger.info("Images ready in %s", image_dir)

        # 5. Assemble video
        if cp.has_stage("video_created") and cp.video_path and os.path.exists(cp.video_path):
            logger.info("RESUMING: Using existing assembled video at %s", cp.video_path)
            video_path = cp.video_path
        else:
            logger.info("Assembling video …")
            style_cfg = get_styles_config().get(style_name, {})
            music_volume_db = self.config.get("music_volume_db", -10)
            tts_language = self.config.get("tts_language", "en")
            voice_config = get_voice_config_from_pipeline(self.config)
            include_music = bool(self.config.get("include_music", True))
            music_path = self.config.get("music_path")

            video_path = create_video(
                script,
                image_dir,
                topic,
                style_cfg=style_cfg,
                music_volume_db=music_volume_db,
                tts_language=tts_language,
                voice_config=voice_config,
                include_music=include_music,
                music_path=music_path,
            )
            cp.video_path = video_path
            cp.mark_stage("video_created")
            save_checkpoint(cp)

        logger.info("Video created: %s", video_path)

        # 6. Build upload metadata from playlist profile
        upload_meta = build_upload_metadata(topic, script, playlist_profile)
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

        # 7. Record result
        if video_id:
            article_ids = cp.article_ids or [a.get("article_id") for a in selected_articles if a.get("article_id")]
            topics_data = [(a.get("topic_key"), a.get("article_id")) for a in selected_articles if a.get("topic_key")]
            
            articles_df = mark_multiple_uploaded(articles_df, article_ids, video_id)
            topic_history_df = append_multiple_processed_topics(
                topic_history_df, topics_data, video_id
            )
            
            save_articles_df(articles_df, self.output_dir)
            save_topic_history_df(topic_history_df, self.output_dir)

            remaining = len(articles_df[articles_df["is_uploaded"] == False])
            logger.info("SUCCESS! https://youtube.com/shorts/%s", video_id)
            
            target_playlist = playlist_profile.get("youtube_playlist")
            if target_playlist:
                logger.info("Organizing into playlist: %s", target_playlist)
                if organize_video(video_id, playlist_profile):
                    logger.info("Video added to playlist: %s", target_playlist)
                else:
                    logger.warning("Failed to add video to playlist: %s", target_playlist)
            
            logger.info("Remaining queue items: %d", remaining)
            self.finalize_successful_run()
            # Cleanup only after successful upload so failed runs keep resume assets
            self.cleanup()
        else:
            logger.warning("Upload failed — video saved locally at %s", video_path)

        logger.info("=" * 50)
        logger.info("Pipeline complete.")
        logger.info("=" * 50)

