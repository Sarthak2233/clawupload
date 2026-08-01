import os
from celery import Celery
from core.logger import get_logger

logger = get_logger(__name__)

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")

celery_app = Celery(
    "clawupload",
    broker=REDIS_URL,
    backend=REDIS_URL
)

celery_app.conf.update(
    task_serializer="json",
    result_expires=3600,
    worker_prefetch_multiplier=1,
    task_acks_late=True,
)

@celery_app.task(bind=True, max_retries=3)
def run_shorts_pipeline_task(self, channel=None):
    """Celery task to run the Shorts idea pipeline for a specific channel."""
    from pipelines.shorts_pipeline import ShortsPipeline
    from core.config import get_shorts_idea_pipeline_config
    from core.state import state
    from utils.audio_options import MusicPathError, resolve_include_music, resolve_music_path

    logger.info("Executing Celery Task: Shorts Pipeline (channel=%s)", channel or "Any")

    try:
        config = get_shorts_idea_pipeline_config()
        config["include_music"] = resolve_include_music(
            cli_music=None,
            env_value=os.getenv("CLAWUPLOAD_INCLUDE_MUSIC"),
            state_value=state.get("audio.include_music"),
        )
        try:
            music_path = resolve_music_path(
                cli_path=None,
                env_path=os.getenv("CLAWUPLOAD_INCLUDE_MUSIC_PATH"),
                state_path=state.get("audio.music_path"),
            )
        except MusicPathError as exc:
            logger.error("Invalid music path for Celery task: %s", exc)
            raise
        if music_path:
            config["music_path"] = music_path
        if channel:
            os.environ["CLAWUPLOAD_ACTIVE_CHANNEL"] = str(channel).strip().upper()
        pipeline = ShortsPipeline(
            config=config,
            target_channel=channel,
            from_file=True,
        )
        pipeline.run()
        return f"Successfully ran shorts pipeline for {channel or 'Any'}"
    except MusicPathError:
        raise
    except Exception as exc:
        logger.error("Shorts pipeline task failed: %s", exc)
        raise self.retry(exc=exc, countdown=300)
