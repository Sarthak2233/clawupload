import base64
import os
import time
from pathlib import Path
from typing import Any

import requests
from PIL import Image, ImageDraw, ImageFont

from core.constants import API_URL, FONT_BOLD, TEMP_IMAGES_DIR
from core.logger import get_logger
from services.media.image_prompts import build_scene_image_prompt, chunk_script_for_images
from services.observability.run_trace import emit_model_io, emit_route_decision
from utils.openrouter import OpenRouterError, openrouter_headers, raise_for_openrouter_response
from utils.parallel import run_parallel
from utils.retry import retry

logger = get_logger(__name__)


def resolve_image_model() -> str:
    """Resolve image model dynamically on every call: env > StudioState > YAML > default."""
    env_val = os.getenv("OPENROUTER_IMAGE_MODEL", "").strip()
    if env_val:
        return env_val
    try:
        from core.state import state

        st_val = str(state.get("cinema.image_model") or "").strip()
        if st_val:
            return st_val
    except Exception:
        pass
    try:
        from core.config import load_config

        caps = load_config("model_capabilities") or {}
        model = str((caps.get("defaults") or {}).get("image_model") or "").strip()
        if model:
            return model
    except Exception:
        pass
    return "google/gemini-2.5-flash-image"


IMAGE_MODEL = resolve_image_model()

_TRANSIENT_CATEGORIES = {"rate_limit", "server"}
_IMAGE_EXTS = (".jpg", ".jpeg", ".png")


def images_ready(image_dir: str | None, num_images: int) -> bool:
    """Return True when image_dir exists and holds at least num_images scene files."""
    if not image_dir or not os.path.isdir(image_dir):
        return False
    existing = [
        f for f in os.listdir(image_dir) if f.lower().endswith(_IMAGE_EXTS)
    ]
    return len(existing) >= num_images


def save_base64_image(data_url: str, output_path: str) -> None:
    """Decode a base64 data URL and write it to disk."""
    if "," in data_url:
        _, encoded = data_url.split(",", 1)
    else:
        encoded = data_url
    image_bytes = base64.b64decode(encoded)
    with open(output_path, "wb") as f:
        f.write(image_bytes)


def create_fallback_images(
    image_dir: str,
    num_images: int = 3,
    *,
    size: tuple[int, int] = (1080, 1920),
) -> None:
    """Create coloured placeholder images when API generation fails."""
    width, height = int(size[0]), int(size[1])
    colors = [(255, 0, 84), (0, 122, 255), (255, 193, 7), (76, 175, 80), (156, 39, 176)]
    for i in range(num_images):
        color = colors[i % len(colors)]
        img = Image.new("RGB", (width, height), color)
        draw = ImageDraw.Draw(img)
        try:
            font: Any = ImageFont.truetype(FONT_BOLD, 80)
        except Exception:
            font = ImageFont.load_default()
        text = f"Scene {i + 1}"
        bbox = draw.textbbox((0, 0), text, font=font)
        text_width = bbox[2] - bbox[0]
        text_height = bbox[3] - bbox[1]
        x = (width - text_width) / 2
        y = (height - text_height) / 2
        draw.text((x, y), text, fill="white", font=font)
        img.save(os.path.join(image_dir, f"scene_{i}.jpg"))


def _extract_image_url(message: dict) -> str | None:
    images = message.get("images") or []
    if not images:
        return None
    first = images[0]
    if isinstance(first, dict):
        url_obj = first.get("image_url") or first.get("url")
        if isinstance(url_obj, dict):
            return url_obj.get("url")
        if isinstance(url_obj, str):
            return url_obj
    return None


def _catalog_try_reuse_image(prompt: str, index: int, output_path: str) -> bool:
    try:
        from services.studio_catalog.api import (
            PublishReuseService,
            get_publish_catalog_context,
            get_studio_catalog,
        )
        from services.studio_catalog.domain.models import GenerationKind

        if not get_publish_catalog_context():
            return False
        svc = PublishReuseService(get_studio_catalog())
        return svc.try_reuse_scene_file(
            visual_prompt=prompt,
            scene_index=index,
            kind=GenerationKind.IMAGE,
            dest_path=output_path,
            model_id=resolve_image_model(),
        )
    except Exception as exc:
        logger.warning("Studio catalog reuse skipped: %s", exc)
        return False


def _catalog_ingest_image(prompt: str, index: int, output_path: str) -> None:
    try:
        from services.studio_catalog.api import (
            PublishReuseService,
            get_publish_catalog_context,
            get_studio_catalog,
        )
        from services.studio_catalog.domain.models import GenerationKind

        if not get_publish_catalog_context() or not os.path.isfile(output_path):
            return
        PublishReuseService(get_studio_catalog()).ingest_generated_file(
            source_path=output_path,
            visual_prompt=prompt,
            scene_index=index,
            kind=GenerationKind.IMAGE,
            model_id=resolve_image_model(),
        )
    except Exception as exc:
        logger.warning("Studio catalog ingest skipped: %s", exc)


@retry(max_attempts=3, delay=5.0, exceptions=(OpenRouterError, requests.RequestException))
def _request_image(
    prompt: str,
    index: int,
    image_dir: str,
    *,
    reference_paths: list[str] | None = None,
) -> bool:
    """Request a single image from OpenRouter. Returns True on success."""
    output_path = os.path.join(image_dir, f"scene_{index}.png")
    if _catalog_try_reuse_image(prompt, index, output_path):
        emit_route_decision(
            task_type="comfy_still",
            scene_index=index,
            chosen_backend="cache",
            reason="cache_hit",
        )
        return True

    model_id = resolve_image_model()
    content: Any = prompt
    refs = [p for p in (reference_paths or []) if p and os.path.isfile(p)]
    if refs:
        parts: list[dict[str, Any]] = [{"type": "text", "text": prompt}]
        for ref in refs[:3]:
            try:
                raw = Path(ref).read_bytes()
                b64 = base64.b64encode(raw).decode("ascii")
                mime = "image/png" if ref.lower().endswith(".png") else "image/jpeg"
                parts.append({"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}})
            except OSError:
                continue
        content = parts

    payload = {
        "model": model_id,
        "messages": [{"role": "user", "content": content}],
        "modalities": ["image"],
    }
    emit_route_decision(
        task_type="comfy_still",
        scene_index=index,
        chosen_backend="openrouter",
        reason="openrouter_image",
        extra={"model": model_id},
    )
    logger.info("Image scene %d: requesting model=%s", index, model_id)
    t0 = time.monotonic()
    response = requests.post(
        API_URL,
        headers=openrouter_headers(title="ClawUpload Image Generator"),
        json=payload,
        timeout=90,
    )
    latency_ms = (time.monotonic() - t0) * 1000.0
    try:
        result = raise_for_openrouter_response(response, context=f"Image scene {index}")
    except OpenRouterError as exc:
        emit_model_io(
            provider="openrouter",
            model=model_id,
            prompt=prompt,
            params={"ref_count": len(refs), "scene_index": index},
            response_preview=str(exc),
            latency_ms=latency_ms,
            http_status=exc.status_code,
            status="error",
            error_category=exc.category,
        )
        if exc.category not in _TRANSIENT_CATEGORIES:
            logger.error(
                "Image scene %d non-retryable (%s): %s",
                index,
                exc.category,
                exc,
            )
            if exc.category == "billing":
                logger.error("Add credits at https://openrouter.ai/credits for model %s", model_id)
        raise

    raw_usage = result.get("usage")
    usage: dict[str, Any] = raw_usage if isinstance(raw_usage, dict) else {}
    raw_cost = usage.get("cost")
    est_cost = float(raw_cost) if isinstance(raw_cost, (int, float)) else 0.01
    if result.get("choices"):
        message = result["choices"][0].get("message", {})
        image_data_url = _extract_image_url(message)
        if image_data_url:
            save_base64_image(image_data_url, output_path)
            _catalog_ingest_image(prompt, index, output_path)
            emit_model_io(
                provider="openrouter",
                model=model_id,
                prompt=prompt,
                params={"ref_count": len(refs), "scene_index": index},
                response_preview="image_saved",
                output_path=output_path,
                latency_ms=latency_ms,
                tokens_in=usage.get("prompt_tokens"),
                tokens_out=usage.get("completion_tokens"),
                estimated_usd=est_cost,
                http_status=response.status_code,
                status="ok",
            )
            logger.info("Image scene %d saved to %s", index, output_path)
            return True
        logger.warning("Image scene %d: API OK but no images in response: %s", index, message.keys())

    emit_model_io(
        provider="openrouter",
        model=model_id,
        prompt=prompt,
        params={"ref_count": len(refs), "scene_index": index},
        response_preview=f"no_image keys={list(result.keys())}",
        latency_ms=latency_ms,
        http_status=response.status_code,
        status="error",
        error_category="empty_image",
    )
    logger.warning("Image scene %d: unexpected response shape: %s", index, list(result.keys()))
    return False


def _try_hub_still(
    prompt: str,
    output_path: str,
    *,
    aspect_ratio: str | None = None,
    reference_paths: list[str] | None = None,
) -> bool:
    """Try zero-tunnel Colab Compute Hub still generation; fail fast when offline/routed off."""
    try:
        import hashlib
        import shutil
        from services.compute_hub.client import ComputeHubClient, should_route_to_hub
        from services.compute_hub.models import HubJob

        if not should_route_to_hub("comfy_still"):
            return False
        refs = [p for p in (reference_paths or []) if p and os.path.isfile(p)][:3]
        ref_sig = "|".join(os.path.basename(p) for p in refs)
        digest = hashlib.sha256(
            f"still|{prompt}|{aspect_ratio or ''}|{ref_sig}".encode("utf-8")
        ).hexdigest()[:12]
        client = ComputeHubClient()
        job = HubJob(
            job_id=f"still_{digest}",
            project="clawupload",
            task_type="comfy_still",
            preferred_gpu_tier="T4_light",
            inputs={"prompt": prompt, "aspect_ratio": aspect_ratio or "9:16"},
        )
        hb = client.read_heartbeat()
        if hb.online and refs:
            staged: list[str] = []
            for idx_ref, ref_path in enumerate(refs):
                try:
                    ext = Path(ref_path).suffix.lower() or ".png"
                    staged.append(client.stage_input_file(job, ref_path, f"ref_{idx_ref}{ext}"))
                except Exception as stage_exc:
                    logger.debug("Skipping ref staging for %s: %s", ref_path, stage_exc)
            if staged:
                job.inputs["ref_paths"] = staged
        hub_res = client.request_and_wait(job, enqueue_if_offline=False)
        if hub_res.status == "hit" and hub_res.paths:
            imgs = [p for p in hub_res.paths if p.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp")]
            if imgs:
                os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
                shutil.copy2(imgs[0], output_path)
                return True
    except Exception as exc:
        logger.debug("Colab Hub still check skipped: %s", exc)
    return False


def generate_single_image(
    prompt: str,
    output_path: str,
    *,
    aspect_ratio: str | None = None,
    reference_paths: list[str] | None = None,
) -> str:
    """Generate one image to a specific path. Raises on failure."""
    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    index = int("".join(filter(str.isdigit, os.path.basename(output_path))) or "0")
    full_prompt = prompt
    if aspect_ratio:
        full_prompt = f"{full_prompt}\nAspect ratio: {aspect_ratio}."
    if _try_hub_still(full_prompt, output_path, aspect_ratio=aspect_ratio, reference_paths=reference_paths):
        _catalog_ingest_image(prompt, index, output_path)
        return output_path
    if _request_image(
        full_prompt,
        index,
        os.path.dirname(output_path),
        reference_paths=reference_paths,
    ):
        expected = os.path.join(os.path.dirname(output_path), f"scene_{index}.png")
        if os.path.isfile(expected) and expected != output_path:
            os.replace(expected, output_path)
        elif not os.path.isfile(output_path):
            os.rename(expected, output_path)
        return output_path
    raise OpenRouterError(f"Failed to generate image for prompt: {prompt[:80]}…")


def generate_images(
    script: str,
    topic: str,
    num_images: int = 3,
    *,
    image_dir: str | None = None,
    prompt_prefix: str = "",
) -> str:
    """Generate scene images grounded in script chunks. Falls back to placeholders on failure."""
    image_dir = image_dir or TEMP_IMAGES_DIR
    os.makedirs(image_dir, exist_ok=True)

    chunks = chunk_script_for_images(script, num_images)
    generated_count = 0
    for i in range(num_images):
        out_path = os.path.join(image_dir, f"scene_{i}.png")
        if os.path.isfile(out_path) and os.path.getsize(out_path) > 0:
            logger.info("Image scene %d exists; skipping.", i)
            generated_count += 1
            continue

        scene_text = chunks[i] if i < len(chunks) else script
        prompt = build_scene_image_prompt(
            scene_text,
            topic=topic,
            index=i,
            total=num_images,
        )
        if prompt_prefix:
            prompt = f"{prompt_prefix}{prompt}"
        if _try_hub_still(prompt, out_path, aspect_ratio="9:16"):
            _catalog_ingest_image(prompt, i, out_path)
            generated_count += 1
            continue
        try:
            success = _request_image(prompt, i, image_dir)
            if success:
                generated_count += 1
        except OpenRouterError as exc:
            logger.error("Image generation failed for scene %d (%s): %s", i, exc.category, exc)
        except Exception as exc:
            logger.error("Image generation failed for scene %d: %s", i, exc)

    if generated_count == 0:
        logger.warning("All image generation attempts failed; using fallback placeholders.")
        create_fallback_images(image_dir, num_images=num_images)

    return image_dir


def generate_scene_images(scenes: list, image_dir: str) -> dict[int, str]:
    """Generate still images for image-type scenes in parallel. Returns scene index -> path."""
    os.makedirs(image_dir, exist_ok=True)
    
    image_scenes = [s for s in scenes if getattr(s, "media_type", "image") == "image"]
    if not image_scenes:
        return {}

    def _gen_one(scene) -> tuple[int, str | None]:
        out_path = os.path.join(image_dir, f"scene_{scene.index:03d}.png")
        if os.path.isfile(out_path) and os.path.getsize(out_path) > 0:
            logger.info("Image for scene %d already exists; skipping generation.", scene.index)
            return scene.index, out_path

        aspect = getattr(scene, "aspect_ratio", None)
        if _try_hub_still(scene.visual_prompt, out_path, aspect_ratio=aspect):
            _catalog_ingest_image(scene.visual_prompt, scene.index, out_path)
            return scene.index, out_path

        try:
            success = _request_image(scene.visual_prompt, scene.index, image_dir)
            if success:
                generated = os.path.join(image_dir, f"scene_{scene.index}.png")
                if os.path.isfile(generated):
                    if generated != out_path:
                        os.replace(generated, out_path)
                    return scene.index, out_path
        except Exception as exc:
            logger.error("Scene image %d failed: %s", scene.index, exc)
        return scene.index, None

    results = run_parallel(_gen_one, image_scenes, desc="Image Generation")
    
    paths: dict[int, str] = {}
    for idx, path in results:
        if path:
            paths[idx] = path
    return paths
