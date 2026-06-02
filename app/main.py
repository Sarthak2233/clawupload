import os
import sys

# Fix for Matplotlib backend issues in headless/Colab environments
import matplotlib
matplotlib.use('Agg')

from core.config import (
    get_all_long_niches,
    get_all_shorts_domains,
    get_long_pipeline_config,
    get_playlists_config,
    get_shorts_pipeline_config,
)
from core.env import validate_env
from core.logger import get_logger
from pipelines.long_video_pipeline import LongVideoPipeline
from pipelines.shorts_pipeline import ShortsPipeline

logger = get_logger(__name__)


def _resolve_pipeline_name() -> str:
    name = os.getenv("CLAWUPLOAD_PIPELINE", "shorts").strip().lower()
    if name in ("shorts", "short", "shorts_rss"):
        return "shorts"
    if name in ("long", "long_idea", "longform", "long-form"):
        return "long"
    raise ValueError(
        f"Unknown CLAWUPLOAD_PIPELINE={name!r}. Use 'shorts' or 'long'."
    )


def main() -> None:
    validate_env()

    pipeline_name = _resolve_pipeline_name()
    playlists_cfg = get_playlists_config()
    
    shorts_playlists = playlists_cfg.get("shorts_playlists", [])
    long_playlists = playlists_cfg.get("long_playlists", [])
    logger.info(
        "Loaded playlist profiles: %d shorts, %d long-form.",
        len(shorts_playlists),
        len(long_playlists),
    )

    if pipeline_name == "long":
        pipeline_cfg = get_long_pipeline_config()
        target_niche = os.getenv("CLAWUPLOAD_NICHE")
        available_niches = get_all_long_niches()
        
        logger.info("Starting long-form hybrid pipeline …")
        logger.info("Available niches: %s", available_niches)
        if target_niche:
            logger.info("Target niche: %s", target_niche)
        
        pipeline = LongVideoPipeline(
            config=pipeline_cfg,
            target_niche=target_niche,
        )
    else:
        pipeline_cfg = get_shorts_pipeline_config()
        target_domain = os.getenv("CLAWUPLOAD_DOMAIN")
        available_domains = get_all_shorts_domains()
        
        if not pipeline_cfg.get("include_audio", True):
            logger.warning("Shorts config has include_audio=false; forcing audio on.")
        
        logger.info("Starting Shorts pipeline (XTTS/gTTS + music) …")
        logger.info("Available domains: %s", available_domains)
        if target_domain:
            logger.info("Target domain filter: %s", target_domain)
        
        pipeline = ShortsPipeline(
            config=pipeline_cfg,
            target_domain=target_domain,
        )

    pipeline.run()


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        logger.error("Fatal error: %s", exc)
        sys.exit(1)
