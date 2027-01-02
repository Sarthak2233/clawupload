import json
import os
import subprocess
import sys

from celery import Celery
from core.logger import get_logger

logger = get_logger(__name__)

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")

celery_app = Celery(
    "clawupload",
    broker=REDIS_URL,
    backend=REDIS_URL,
)

celery_app.conf.update(
    task_serializer="json",
    result_expires=3600,
    worker_prefetch_multiplier=1,
    task_acks_late=True,
)


@celery_app.task(bind=True, max_retries=3)
def run_shorts_pipeline_task(self, channel=None):
    """Celery task to run the Shorts idea pipeline in an isolated per-channel subprocess."""
    from core.state import state
    from services.storage.channel_credentials import build_channel_process_env
    from utils.audio_options import MusicPathError, resolve_include_music, resolve_music_path

    ch = str(channel or "").strip().upper() or None
    logger.info("Executing Celery Task: Shorts Pipeline (channel=%s)", ch or "Any")

    try:
        include_music = resolve_include_music(
            cli_music=None,
            env_value=os.getenv("CLAWUPLOAD_INCLUDE_MUSIC"),
            state_value=state.get_channel_setting(ch, "audio.include_music", True),
        )
        music_path = resolve_music_path(
            cli_path=None,
            env_path=os.getenv("CLAWUPLOAD_INCLUDE_MUSIC_PATH"),
            state_path=state.get_channel_setting(ch, "audio.music_path"),
        )
        payload = {
            "pipeline": "shorts",
            "channel": ch or "",
            "from_file": True,
            "include_music": include_music,
            "music_path": music_path,
        }
        env = build_channel_process_env(ch) if ch else dict(os.environ)
        env["PYTHONPATH"] = os.path.join(os.path.dirname(__file__), "..", "..")
        res = subprocess.run(
            [sys.executable, "-m", "control_api.run_worker", "--payload", json.dumps(payload)],
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        if res.returncode != 0:
            raise RuntimeError(f"Channel worker failed ({res.returncode}): {res.stderr[-500:]}")
        return f"Successfully ran shorts pipeline for {ch or 'Any'}"
    except MusicPathError as exc:
        logger.error("Invalid music path for Celery task: %s", exc)
        raise
    except Exception as exc:
        logger.error("Shorts pipeline task failed: %s", exc)
        raise self.retry(exc=exc, countdown=300)
