"""Isolated per-channel subprocess runner for Shorts and Long pipelines.

Invoked via ``python -m control_api.run_worker --payload <json>`` so each
channel run gets its own process ``os.environ`` and ``CLAWUPLOAD_CHANNEL_SCOPE`` dirs.
"""

from __future__ import annotations

import argparse
import json
import os
import sys

from core.logger import get_logger
from services.control_plane.run_registry import update_run

logger = get_logger(__name__)


def execute_payload(payload: dict) -> None:
    run_id = str(payload.get("run_id") or "")
    pipeline = str(payload.get("pipeline") or "shorts").strip().lower()
    channel = str(payload.get("channel") or "").strip().upper()
    topic = payload.get("topic")
    prompt_override = payload.get("prompt_override")
    from_file = bool(payload.get("from_file", True))
    niche = payload.get("niche")
    num_scenes = payload.get("num_scenes")
    num_images = payload.get("num_images")
    include_music = payload.get("include_music")
    music_path = payload.get("music_path")
    dry_run = payload.get("dry_run")

    from core.state import state
    from services.observability.run_trace import bind_run_trace, emit_graph_node

    if run_id:
        os.environ["CLAWUPLOAD_RUN_ID"] = run_id
        update_run(run_id, status="running", stage=pipeline)

    try:
        with bind_run_trace(
            run_id or None,
            pipeline=pipeline,
            channel=channel or None,
            config_snapshot={"niche": niche, "num_scenes": num_scenes, "num_images": num_images, "dry_run": dry_run},
        ):
            emit_graph_node(
                graph=pipeline,
                node="topic_curator" if pipeline == "long" else "topic_store",
                status="enter",
                phase="started",
            )
            if dry_run is not None:
                os.environ["CLAWUPLOAD_DRY_RUN"] = "1" if dry_run else "0"
            if pipeline == "long":
                from core.config import get_long_pipeline_config
                from pipelines.long_video_pipeline import LongVideoPipeline
                from services.control_plane.effective_config import apply_pipeline_state_overrides

                cfg = apply_pipeline_state_overrides(
                    "long",
                    get_long_pipeline_config() or {},
                    channel=channel,
                    request_overrides={
                        "num_scenes": num_scenes,
                        "num_images": num_images,
                        "include_music": include_music,
                        "music_path": music_path,
                    },
                )
                if topic:
                    os.environ["CLAWUPLOAD_TOPIC"] = str(topic)
                LongVideoPipeline(
                    config=cfg,
                    target_niche=niche or state.get_channel_setting(channel, "active_configurations.long.default_niche"),
                    prompt_override=prompt_override,
                ).run()
            else:
                from core.config import get_shorts_idea_pipeline_config
                from pipelines.shorts_pipeline import ShortsPipeline
                from services.control_plane.effective_config import apply_pipeline_state_overrides

                cfg = apply_pipeline_state_overrides(
                    "shorts",
                    get_shorts_idea_pipeline_config() or {},
                    channel=channel,
                    request_overrides={
                        "num_scenes": num_scenes,
                        "num_images": num_images,
                        "include_music": include_music,
                        "music_path": music_path,
                    },
                )
                ShortsPipeline(
                    config=cfg,
                    target_channel=channel,
                    topic_override=topic,
                    prompt_override=prompt_override,
                    from_file=from_file and not topic,
                ).run()
            emit_graph_node(graph=pipeline, node="youtube_uploader", status="exit", phase="done")
        if run_id:
            update_run(run_id, status="completed", stage="done")
    except Exception as exc:
        emit_graph_node(graph=pipeline, node="pipeline", status="error", phase="failed", detail={"error": str(exc)[:240]})
        logger.error("Isolated run worker failed (channel=%s run_id=%s): %s", channel, run_id, exc)
        if run_id:
            update_run(run_id, status="failed", error=str(exc))
        raise


def main() -> None:
    parser = argparse.ArgumentParser(description="ClawUpload isolated channel run worker")
    parser.add_argument("--payload", required=True, help="JSON run payload")
    args = parser.parse_args()
    payload = json.loads(args.payload)
    try:
        execute_payload(payload)
    except Exception:
        sys.exit(1)


if __name__ == "__main__":
    main()
