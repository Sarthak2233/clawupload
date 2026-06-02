import os

from core.config import (
    get_styles_config,
    get_playlist_for_domain,
    get_default_shorts_profile,
    get_all_shorts_domains,
)
from core.logger import get_logger
from pipelines.base_pipeline import BasePipeline
from services.content.rss_service import refresh_active_article_queue
from services.content.script_writer import generate_script
from services.media.image_generator import generate_images
from services.storage.metadata_store import (
    all_uploaded,
    append_processed_topic,
    ensure_storage_paths,
    get_unuploaded_domains,
    has_unuploaded,
    load_articles_df,
    load_topic_history_df,
    mark_uploaded,
    save_articles_df,
    save_topic_history_df,
    select_random_unuploaded,
    select_unuploaded_by_domain,
)
from services.audio.voice_generator import get_voice_config_from_pipeline
from services.video.assembler import create_video
from services.youtube.playlist_manager import organize_video
from services.youtube.uploader import upload_to_youtube, build_upload_metadata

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
    ):
        super().__init__(config)
        self.output_dir = output_dir
        self.target_domain = target_domain or os.getenv("CLAWUPLOAD_DOMAIN")

    def _select_article(self, articles_df, topic_history_df):
        """
        Select an article, optionally filtering by target domain.
        If no target domain, picks from any domain with unuploaded articles.
        """
        if articles_df.empty or all_uploaded(articles_df) or not has_unuploaded(articles_df):
            logger.info("Active queue exhausted — fetching fresh trending articles.")
            articles_df, topic_history_df = refresh_active_article_queue(self.output_dir)

        if self.target_domain:
            selected = select_unuploaded_by_domain(articles_df, self.target_domain)
            if not selected:
                logger.warning(
                    "No unuploaded articles for domain '%s', trying any domain.",
                    self.target_domain,
                )
                selected = select_random_unuploaded(articles_df)
        else:
            selected = select_random_unuploaded(articles_df)

        return selected, articles_df, topic_history_df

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

        available_domains = get_unuploaded_domains(articles_df)
        logger.info("Available domains with unuploaded articles: %s", available_domains)

        if self.target_domain:
            logger.info("Target domain filter: %s", self.target_domain)

        # 1. Select article
        logger.info("Selecting article from queue …")
        selected_article, articles_df, topic_history_df = self._select_article(
            articles_df, topic_history_df
        )
        if not selected_article:
            logger.error("No eligible articles available after refresh. Aborting.")
            return

        topic = selected_article["title"]
        domain = selected_article.get("domain", "general")
        logger.info(
            "Selected: '%s' | source=%s | domain=%s",
            topic,
            selected_article.get("source", ""),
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
        logger.info("Generating script …")
        script = generate_script(topic, selected_article)
        if not script:
            logger.error("Script generation failed. Aborting.")
            return
        logger.info("Script: %s …", script[:100])

        # 4. Generate images
        logger.info("Generating scene images …")
        num_images = self.config.get("num_images", 3)
        image_dir = generate_images(script, topic, num_images=num_images)
        self.register_temp_dir(image_dir)
        logger.info("Images ready in %s", image_dir)

        # 5. Assemble video
        logger.info("Assembling video …")
        style_cfg = get_styles_config().get(style_name, {})
        music_volume_db = self.config.get("music_volume_db", -10)
        tts_language = self.config.get("tts_language", "en")
        voice_config = get_voice_config_from_pipeline(self.config)

        video_path = create_video(
            script,
            image_dir,
            topic,
            style_cfg=style_cfg,
            music_volume_db=music_volume_db,
            tts_language=tts_language,
            voice_config=voice_config,
        )
        logger.info("Video created: %s", video_path)

        # 6. Build upload metadata from playlist profile
        upload_meta = build_upload_metadata(topic, script, playlist_profile)
        logger.info("Uploading to YouTube …")
        logger.info("Title: %s", upload_meta["title"])
        logger.info("Category: %s | Tags: %s", upload_meta["category_id"], upload_meta["tags"][:5])

        video_id = None
        try:
            video_id = upload_to_youtube(
                video_path,
                upload_meta["title"],
                upload_meta["description"],
                tags=upload_meta["tags"],
                category_id=upload_meta["category_id"],
            )
        except Exception as exc:
            logger.error("YouTube upload failed: %s", exc)

        # 7. Record result
        article_id = selected_article.get("article_id")
        topic_key = selected_article.get("topic_key")

        if video_id:
            articles_df = mark_uploaded(articles_df, article_id, video_id)
            topic_history_df = append_processed_topic(
                topic_history_df, topic_key, article_id, video_id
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
        else:
            logger.warning("Upload failed — video saved locally at %s", video_path)

        # 8. Cleanup temp assets
        self.cleanup()
        logger.info("=" * 50)
        logger.info("Pipeline complete.")
        logger.info("=" * 50)
