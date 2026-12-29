"""OpenRouter async video generation for long-form silent source clips."""

from __future__ import annotations

import os
import time
from typing import Any

import requests

from core.constants import OPENROUTER_VIDEOS_URL, TEMP_CLIPS_DIR
from core.logger import get_logger
from utils.openrouter import OpenRouterError, openrouter_headers, raise_for_openrouter_response
from utils.parallel import run_parallel
from utils.retry import retry

logger = get_logger(__name__)

DEFAULT_VIDEO_MODEL = os.getenv("OPENROUTER_VIDEO_MODEL", "bytedance/seedance-1-5-pro")
_TRANSIENT_CATEGORIES = {"rate_limit", "server"}


@retry(max_attempts=2, delay=10.0, exceptions=(OpenRouterError, requests.RequestException))
def submit_video_job(
    prompt: str,
    *,
    model: str | None = None,
    duration: int | None = None,
    resolution: str = "480p",
    aspect_ratio: str = "9:16",
    generate_audio: bool = False,
) -> dict[str, Any]:
    """
    Submit a video generation job to OpenRouter.
    Model clips are always requested without audio (generate_audio=False).
    """
    payload: dict[str, Any] = {
        "model": model or DEFAULT_VIDEO_MODEL,
        "prompt": prompt,
        "resolution": resolution,
        "aspect_ratio": aspect_ratio,
        "generate_audio": generate_audio,
    }
    if duration is not None:
        payload["duration"] = duration

    logger.info(
        "Submitting video job model=%s generate_audio=%s resolution=%s",
        payload["model"],
        generate_audio,
        resolution,
    )
    response = requests.post(
        OPENROUTER_VIDEOS_URL,
        headers=openrouter_headers(title="ClawUpload Video Generator"),
        json=payload,
        timeout=60,
    )
    return raise_for_openrouter_response(response, context="Video job submit")


def poll_video_job(
    polling_url: str,
    *,
    poll_interval: float = 10.0,
    timeout: float = 600.0,
) -> dict[str, Any]:
    """Poll until the video job completes or fails."""
    deadline = time.time() + timeout
    headers = openrouter_headers(title="ClawUpload Video Generator")

    while time.time() < deadline:
        response = requests.get(polling_url, headers=headers, timeout=60)
        status_data = raise_for_openrouter_response(response, context="Video job poll")
        status = status_data.get("status", "unknown")
        logger.info("Video job %s status: %s", status_data.get("id", "?"), status)

        if status == "completed":
            return status_data
        if status in ("failed", "cancelled", "expired"):
            raise OpenRouterError(
                f"Video generation {status}: {status_data.get('error', 'Unknown error')}",
                category="client",
            )
        time.sleep(poll_interval)

    raise OpenRouterError(f"Video job timed out after {timeout}s", category="server")


def download_video_content(content_url: str, output_path: str) -> str:
    """Download completed video bytes to disk."""
    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    headers = openrouter_headers(title="ClawUpload Video Generator")
    response = requests.get(content_url, headers=headers, timeout=120)
    if not response.ok:
        raise OpenRouterError(
            f"Video download failed ({response.status_code})",
            status_code=response.status_code,
            category=classify_download_error(response.status_code),
        )
    with open(output_path, "wb") as f:
        f.write(response.content)
    logger.info("Downloaded silent video clip to %s (%.1f KB)", output_path, len(response.content) / 1024)
    return output_path


def classify_download_error(status_code: int) -> str:
    if status_code >= 500:
        return "server"
    if status_code == 429:
        return "rate_limit"
    return "client"


def generate_silent_video_clip(
    prompt: str,
    output_path: str,
    *,
    model: str | None = None,
    duration: int | None = 6,
    resolution: str = "720p",
    aspect_ratio: str = "9:16",
    poll_interval: float = 10.0,
    poll_timeout: float = 600.0,
) -> str:
    """
    Full workflow: check Colab Compute Hub (if enabled), else submit → poll → download via OpenRouter.
    """
    try:
        import hashlib
        import shutil
        from services.compute_hub.client import ComputeHubClient, should_route_to_hub
        from services.compute_hub.models import HubJob

        if should_route_to_hub("comfy_clip"):
            digest = hashlib.sha256(f"clip|{prompt}|{aspect_ratio}:{duration or 0}".encode("utf-8")).hexdigest()[:12]
            client = ComputeHubClient()
            job = HubJob(
                job_id=f"clip_{digest}",
                project="clawupload",
                task_type="comfy_clip",
                preferred_gpu_tier="L4_media",
                inputs={"prompt": prompt, "aspect_ratio": aspect_ratio, "duration_sec": duration},
            )
            hub_res = client.request_and_wait(job, enqueue_if_offline=False)
            if hub_res.status == "hit" and hub_res.paths:
                vids = [p for p in hub_res.paths if p.suffix.lower() in (".mp4", ".mov", ".webm")]
                if vids:
                    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
                    shutil.copy2(vids[0], output_path)
                    return output_path
    except Exception as exc:
        logger.debug("Colab Hub clip check skipped: %s", exc)
    job = submit_video_job(
        prompt,
        model=model,
        duration=duration,
        resolution=resolution,
        aspect_ratio=aspect_ratio,
        generate_audio=False,
    )
    job_id = job.get("id", "unknown")
    polling_url = job.get("polling_url") or f"{OPENROUTER_VIDEOS_URL}/{job_id}"

    completed = poll_video_job(
        polling_url,
        poll_interval=poll_interval,
        timeout=poll_timeout,
    )
    urls = completed.get("unsigned_urls") or []
    if not urls:
        content_url = f"{OPENROUTER_VIDEOS_URL}/{job_id}/content?index=0"
    else:
        content_url = urls[0]

    return download_video_content(content_url, output_path)


def generate_clips_for_scenes(
    scenes: list,
    clips_dir: str | None = None,
    config: dict | None = None,
) -> dict[int, str]:
    """
    Generate silent video clips for scenes marked as video type in parallel.
    Returns mapping scene.index -> clip path.
    """
    cfg = config or {}
    clips_dir = clips_dir or TEMP_CLIPS_DIR
    os.makedirs(clips_dir, exist_ok=True)

    video_scenes = [s for s in scenes if getattr(s, "media_type", "image") == "video"]
    if not video_scenes:
        return {}

    model = cfg.get("video_model", DEFAULT_VIDEO_MODEL)
    resolution = cfg.get("video_resolution", "720p")
    aspect_ratio = cfg.get("video_aspect_ratio", "9:16")
    poll_interval = float(cfg.get("poll_interval_seconds", 10))
    poll_timeout = float(cfg.get("poll_timeout_seconds", 600))
    clip_duration = cfg.get("video_clip_duration", 6)

    def _catalog_clip_hooks(scene, out_path: str, *, after: bool) -> None:
        try:
            from services.studio_catalog.api import (
                PublishReuseService,
                get_publish_catalog_context,
                get_studio_catalog,
            )
            from services.studio_catalog.domain.models import GenerationKind

            if not get_publish_catalog_context():
                return
            svc = PublishReuseService(get_studio_catalog())
            if after and os.path.isfile(out_path):
                svc.ingest_generated_file(
                    source_path=out_path,
                    visual_prompt=scene.visual_prompt,
                    scene_index=scene.index,
                    kind=GenerationKind.VIDEO_CLIP,
                    model_id=model,
                )
        except Exception as exc:
            logger.warning("Studio catalog clip hook skipped: %s", exc)

    def _try_reuse_clip(scene, out_path: str) -> bool:
        try:
            from services.studio_catalog.api import (
                PublishReuseService,
                get_publish_catalog_context,
                get_studio_catalog,
            )
            from services.studio_catalog.domain.models import GenerationKind

            if not get_publish_catalog_context():
                return False
            return PublishReuseService(get_studio_catalog()).try_reuse_scene_file(
                visual_prompt=scene.visual_prompt,
                scene_index=scene.index,
                kind=GenerationKind.VIDEO_CLIP,
                dest_path=out_path,
                model_id=model,
            )
        except Exception as exc:
            logger.warning("Studio catalog clip reuse skipped: %s", exc)
            return False

    def _gen_one(scene) -> tuple[int, str | None]:
        out_path = os.path.join(clips_dir, f"scene_{scene.index:03d}.mp4")
        if os.path.isfile(out_path) and os.path.getsize(out_path) > 0:
            logger.info("Video clip for scene %d already exists; skipping generation.", scene.index)
            return scene.index, out_path

        if _try_reuse_clip(scene, out_path):
            return scene.index, out_path

        try:
            generate_silent_video_clip(
                scene.visual_prompt,
                out_path,
                model=model,
                duration=clip_duration,
                resolution=resolution,
                aspect_ratio=aspect_ratio,
                poll_interval=poll_interval,
                poll_timeout=poll_timeout,
            )
            _catalog_clip_hooks(scene, out_path, after=True)
            return scene.index, out_path
        except OpenRouterError as exc:
            logger.error(
                "Video clip generation failed for scene %d (%s): %s",
                scene.index,
                exc.category,
                exc,
            )
        except Exception as exc:
            logger.error("Video clip generation failed for scene %d: %s", scene.index, exc)
        return scene.index, None

    results = run_parallel(_gen_one, video_scenes, desc="Video Clip Generation")
    
    clip_paths: dict[int, str] = {}
    for idx, path in results:
        if path:
            clip_paths[idx] = path
    return clip_paths
