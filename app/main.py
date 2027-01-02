import os
import sys
from typing import Any

# Fix for Matplotlib backend issues in headless/Colab environments
import matplotlib
matplotlib.use('Agg')

from core.config import (
    get_all_long_niches,
    get_all_shorts_channels,
    get_long_pipeline_config,
    get_playlists_config,
    get_shorts_idea_pipeline_config,
    validate_env,
)
from core.logger import get_logger
from core.state import state
from pipelines.long_video_pipeline import LongVideoPipeline
from pipelines.shorts_pipeline import ShortsPipeline

logger = get_logger(__name__)


def _resolve_pipeline_name() -> str:
    name = os.getenv("CLAWUPLOAD_PIPELINE")
    if not name:
        name = "shorts"

    name = name.strip().lower()
    if name in ("shorts", "short", "shorts_idea", "shorts_rss"):
        return "shorts"
    if name in ("long", "long_idea", "longform", "long-form"):
        return "long"
    raise ValueError(
        f"Unknown pipeline={name!r}. Use 'shorts' or 'long'."
    )


def main() -> None:
    validate_env()

    if state.get("runtime_overrides.pause_all_uploads"):
        logger.warning("All uploads are paused via StudioState. Exiting.")
        return

    pipeline_name = _resolve_pipeline_name()
    get_playlists_config()

    pipeline: Any = None
    if pipeline_name == "long":
        pipeline_cfg = get_long_pipeline_config()
        target_niche = os.getenv("CLAWUPLOAD_NICHE") or state.get("active_configurations.long.default_niche")
        available_niches = get_all_long_niches()

        logger.info("Starting long-form hybrid pipeline …")
        logger.info("Available niches: %s", available_niches)
        logger.info("Target niche: %s", target_niche)

        pipeline = LongVideoPipeline(
            config=pipeline_cfg,
            target_niche=target_niche,
        )
    else:
        pipeline_cfg = get_shorts_idea_pipeline_config()
        target_channel = (
            os.getenv("CLAWUPLOAD_ACTIVE_CHANNEL")
            or state.get("active_configurations.active_channel_id")
            or state.get("active_configurations.shorts.default_channel")
        )
        if target_channel:
            from services.storage.channel_credentials import apply_channel_credentials

            apply_channel_credentials(str(target_channel))
        available_channels = get_all_shorts_channels()

        logger.info("Starting Shorts idea pipeline (hybrid 9:16) …")
        logger.info("Available channels: %s", available_channels)
        logger.info("Target channel: %s", target_channel or "Any")

        from_file = bool(os.getenv("CLAWUPLOAD_FROM_FILE", "1"))
        pipeline = ShortsPipeline(
            config=pipeline_cfg,
            target_channel=target_channel,
            topic_override=os.getenv("CLAWUPLOAD_TOPIC"),
            from_file=from_file and not os.getenv("CLAWUPLOAD_TOPIC"),
        )

    pipeline.run()


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        logger.error("Fatal error: %s", exc)
        sys.exit(1)
