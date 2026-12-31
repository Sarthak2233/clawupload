"""OpenRouter async video generation with I2V frame_images chaining and dynamic model resolution."""

from __future__ import annotations

import base64
import hashlib
import mimetypes
import os
import shutil
import time
from pathlib import Path
from typing import Any

import requests

from core.constants import OPENROUTER_VIDEOS_URL, TEMP_CLIPS_DIR
from core.logger import get_logger
from services.observability.run_trace import emit_model_io, emit_route_decision
from services.video import video_models_probe
from utils.openrouter import OpenRouterError, openrouter_headers, raise_for_openrouter_response
from utils.parallel import run_parallel
from utils.retry import retry

logger = get_logger(__name__)


class I2VRejectedError(Exception):
    """Raised when provider rejects frame_images (HTTP 400) while require_i2v is enabled."""

    def __init__(self, message: str, *, status_code: int = 400, model: str = ""):
        super().__init__(message)
        self.status_code = status_code
        self.category = "i2v_rejected"
        self.model = model


def resolve_video_model() -> str:
    """Resolve video model dynamically on every call: env > StudioState > YAML > default."""
    env_val = os.getenv("OPENROUTER_VIDEO_MODEL", "").strip()
    if env_val:
        return env_val
    try:
        from core.state import state

        st_val = str(state.get("cinema.video_model") or "").strip()
        if st_val:
            return st_val
    except Exception:
        pass
    try:
        from core.config import load_config

        caps = load_config("model_capabilities") or {}
        model = str((caps.get("defaults") or {}).get("video_model") or "").strip()
        if model:
            return model
    except Exception:
        pass
    return "bytedance/seedance-1-5-pro"


DEFAULT_VIDEO_MODEL = resolve_video_model()
_TRANSIENT_CATEGORIES = {"rate_limit", "server"}


def _file_to_data_url(path: str, *, default_mime: str = "image/png") -> str:
    raw = Path(path).read_bytes()
    guessed, _ = mimetypes.guess_type(path)
    mime = guessed or default_mime
    b64 = base64.b64encode(raw).decode("ascii")
    return f"data:{mime};base64,{b64}"


def _build_video_payload(
    prompt: str,
    *,
    model_id: str,
    duration: int | None,
    resolution: str,
    aspect_ratio: str,
    generate_audio: bool,
    first_frame_path: str | None = None,
    last_frame_path: str | None = None,
    audio_ref_path: str | None = None,
    reference_paths: list[str] | None = None,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "model": model_id,
        "prompt": prompt,
        "resolution": resolution,
        "aspect_ratio": aspect_ratio,
        "generate_audio": generate_audio,
    }
    if duration is not None:
        payload["duration"] = duration

    frame_images: list[dict[str, str]] = []
    use_first = bool(first_frame_path and os.path.isfile(first_frame_path))
    use_last = bool(last_frame_path and os.path.isfile(last_frame_path))
    if use_first or use_last:
        if video_models_probe.supports_first_frame(model_id):
            if use_first and first_frame_path:
                frame_images.append(
                    {
                        "frame_type": "first_frame",
                        "url": _file_to_data_url(first_frame_path, default_mime="image/png"),
                    }
                )
            if use_last and last_frame_path:
                frame_images.append(
                    {
                        "frame_type": "last_frame",
                        "url": _file_to_data_url(last_frame_path, default_mime="image/png"),
                    }
                )
            if frame_images:
                payload["frame_images"] = frame_images

    # Never mix frame_images + input_references unless the model probe explicitly allows both.
    refs = [p for p in (reference_paths or []) if p and os.path.isfile(p)]
    if refs and (not frame_images or video_models_probe.supports_input_references(model_id)):
        if not frame_images and video_models_probe.supports_input_references(model_id):
            payload["input_references"] = [
                {"image_url": {"url": _file_to_data_url(r, default_mime="image/png")}} for r in refs[:3]
            ]

    if audio_ref_path and os.path.isfile(audio_ref_path) and video_models_probe.supports_audio_ref(model_id):
        payload["audio_url"] = _file_to_data_url(audio_ref_path, default_mime="audio/wav")

    return payload


@retry(max_attempts=2, delay=10.0, exceptions=(OpenRouterError, requests.RequestException))
def submit_video_job(
    prompt: str,
    *,
    model: str | None = None,
    duration: int | None = None,
    resolution: str = "480p",
    aspect_ratio: str = "9:16",
    generate_audio: bool = False,
    first_frame_path: str | None = None,
    last_frame_path: str | None = None,
    audio_ref_path: str | None = None,
    reference_paths: list[str] | None = None,
    require_i2v: bool = False,
    allow_t2v_fallback: bool = False,
) -> dict[str, Any]:
    """Submit a video generation job to OpenRouter with optional frame_images I2V chaining."""
    model_id = (model or "").strip() or resolve_video_model()
    payload = _build_video_payload(
        prompt,
        model_id=model_id,
        duration=duration,
        resolution=resolution,
        aspect_ratio=aspect_ratio,
        generate_audio=generate_audio,
        first_frame_path=first_frame_path,
        last_frame_path=last_frame_path,
        audio_ref_path=audio_ref_path,
        reference_paths=reference_paths,
    )
    has_frame_images = "frame_images" in payload
    logger.info(
        "Submitting video job model=%s generate_audio=%s resolution=%s i2v=%s",
        model_id,
        generate_audio,
        resolution,
        has_frame_images,
    )
    t0 = time.monotonic()
    response = requests.post(
        OPENROUTER_VIDEOS_URL,
        headers=openrouter_headers(title="ClawUpload Video Generator"),
        json=payload,
        timeout=60,
    )
    latency_ms = (time.monotonic() - t0) * 1000.0
    if response.status_code == 400 and has_frame_images:
        emit_model_io(
            provider="openrouter",
            model=model_id,
            prompt=prompt,
            params={
                "resolution": resolution,
                "aspect_ratio": aspect_ratio,
                "duration": duration,
                "generate_audio": generate_audio,
                "i2v": True,
            },
            response_preview=response.text[:500] if isinstance(response.text, str) else "HTTP 400",
            latency_ms=latency_ms,
            http_status=400,
            status="error",
            error_category="i2v_rejected",
        )
        if require_i2v and not allow_t2v_fallback:
            raise I2VRejectedError(
                f"Provider rejected frame_images (HTTP 400) for {model_id}; paused to avoid unanchored T2V spend.",
                status_code=400,
                model=model_id,
            )
        # Explicit opt-in T2V fallback when allowed
        fallback_payload = {k: v for k, v in payload.items() if k != "frame_images"}
        response = requests.post(
            OPENROUTER_VIDEOS_URL,
            headers=openrouter_headers(title="ClawUpload Video Generator"),
            json=fallback_payload,
            timeout=60,
        )
        latency_ms = (time.monotonic() - t0) * 1000.0

    try:
        data = raise_for_openrouter_response(response, context="Video job submit")
    except OpenRouterError as exc:
        emit_model_io(
            provider="openrouter",
            model=model_id,
            prompt=prompt,
            params={
                "resolution": resolution,
                "aspect_ratio": aspect_ratio,
                "duration": duration,
                "generate_audio": generate_audio,
                "i2v": has_frame_images,
            },
            response_preview=str(exc),
            latency_ms=latency_ms,
            http_status=exc.status_code,
            status="error",
            error_category=exc.category,
        )
        raise

    emit_model_io(
        provider="openrouter",
        model=model_id,
        prompt=prompt,
        params={
            "resolution": resolution,
            "aspect_ratio": aspect_ratio,
            "duration": duration,
            "generate_audio": generate_audio,
            "i2v": has_frame_images,
        },
        response_preview=f"job_id={data.get('id')} status={data.get('status')}",
        latency_ms=latency_ms,
        http_status=response.status_code,
        status="ok",
    )
    return data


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
    logger.info("Downloaded video clip to %s (%.1f KB)", output_path, len(response.content) / 1024)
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
    first_frame_path: str | None = None,
    last_frame_path: str | None = None,
    audio_ref_path: str | None = None,
    reference_paths: list[str] | None = None,
    generate_audio: bool = False,
    require_i2v: bool = False,
    allow_t2v_fallback: bool = False,
    skip_hub: bool = False,
) -> str:
    """Full workflow: check Colab Compute Hub (if enabled), else submit -> poll -> download via OpenRouter."""
    model_id = (model or "").strip() or resolve_video_model()
    if not skip_hub:
        try:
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

    emit_route_decision(
        task_type="comfy_clip",
        scene_index=None,
        chosen_backend="openrouter",
        reason="openrouter_clip_audio" if generate_audio else "openrouter_clip_silent",
        extra={"model": model_id, "resolution": resolution, "i2v": bool(first_frame_path)},
    )
    job = submit_video_job(
        prompt,
        model=model_id,
        duration=duration,
        resolution=resolution,
        aspect_ratio=aspect_ratio,
        generate_audio=generate_audio,
        first_frame_path=first_frame_path,
        last_frame_path=last_frame_path,
        audio_ref_path=audio_ref_path,
        reference_paths=reference_paths,
        require_i2v=require_i2v,
        allow_t2v_fallback=allow_t2v_fallback,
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
    """Generate silent video clips for scenes marked as video type in parallel."""
    cfg = config or {}
    clips_dir = clips_dir or TEMP_CLIPS_DIR
    os.makedirs(clips_dir, exist_ok=True)

    video_scenes = [s for s in scenes if getattr(s, "media_type", "image") == "video"]
    if not video_scenes:
        return {}

    model = cfg.get("video_model") or resolve_video_model()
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
            emit_route_decision(
                task_type="comfy_clip",
                scene_index=scene.index,
                chosen_backend="cache",
                reason="cache_hit",
            )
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
