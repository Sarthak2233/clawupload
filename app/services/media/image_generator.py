import base64
import os

import requests
from PIL import Image, ImageDraw, ImageFont

from core.constants import API_URL, FONT_BOLD, TEMP_IMAGES_DIR
from core.logger import get_logger
from utils.openrouter import OpenRouterError, openrouter_headers, raise_for_openrouter_response
from utils.retry import retry

logger = get_logger(__name__)

IMAGE_MODEL = os.getenv("OPENROUTER_IMAGE_MODEL", "black-forest-labs/flux.2-klein-4b")

_TRANSIENT_CATEGORIES = {"rate_limit", "server"}


def save_base64_image(data_url: str, output_path: str) -> None:
    """Decode a base64 data URL and write it to disk."""
    if "," in data_url:
        _, encoded = data_url.split(",", 1)
    else:
        encoded = data_url
    image_bytes = base64.b64decode(encoded)
    with open(output_path, "wb") as f:
        f.write(image_bytes)


def create_fallback_images(image_dir: str, num_images: int = 3) -> None:
    """Create coloured placeholder images when API generation fails."""
    colors = [(255, 0, 84), (0, 122, 255), (255, 193, 7), (76, 175, 80), (156, 39, 176)]
    for i in range(num_images):
        color = colors[i % len(colors)]
        img = Image.new("RGB", (1080, 1920), color)
        draw = ImageDraw.Draw(img)
        try:
            font = ImageFont.truetype(FONT_BOLD, 80)
        except Exception:
            font = ImageFont.load_default()
        text = f"Scene {i + 1}"
        bbox = draw.textbbox((0, 0), text, font=font)
        text_width = bbox[2] - bbox[0]
        text_height = bbox[3] - bbox[1]
        x = (1080 - text_width) / 2
        y = (1920 - text_height) / 2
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


@retry(max_attempts=3, delay=5.0, exceptions=(OpenRouterError, requests.RequestException))
def _request_image(prompt: str, index: int, image_dir: str) -> bool:
    """Request a single image from OpenRouter. Returns True on success."""
    payload = {
        "model": IMAGE_MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "modalities": ["image"],
    }
    logger.info("Image scene %d: requesting model=%s", index, IMAGE_MODEL)
    response = requests.post(
        API_URL,
        headers=openrouter_headers(title="ClawUpload Image Generator"),
        json=payload,
        timeout=90,
    )
    try:
        result = raise_for_openrouter_response(response, context=f"Image scene {index}")
    except OpenRouterError as exc:
        if exc.category not in _TRANSIENT_CATEGORIES:
            logger.error(
                "Image scene %d non-retryable (%s): %s",
                index,
                exc.category,
                exc,
            )
            if exc.category == "billing":
                logger.error("Add credits at https://openrouter.ai/credits for model %s", IMAGE_MODEL)
        raise

    if result.get("choices"):
        message = result["choices"][0].get("message", {})
        image_data_url = _extract_image_url(message)
        if image_data_url:
            output_path = os.path.join(image_dir, f"scene_{index}.png")
            save_base64_image(image_data_url, output_path)
            logger.info("Image scene %d saved to %s", index, output_path)
            return True
        logger.warning("Image scene %d: API OK but no images in response: %s", index, message.keys())

    logger.warning("Image scene %d: unexpected response shape: %s", index, list(result.keys()))
    return False


def generate_single_image(prompt: str, output_path: str) -> str:
    """Generate one image to a specific path. Raises on failure."""
    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    index = int("".join(filter(str.isdigit, os.path.basename(output_path))) or "0")
    if _request_image(prompt, index, os.path.dirname(output_path)):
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
    """Generate scene images for the video. Falls back to placeholder images on failure."""
    image_dir = image_dir or TEMP_IMAGES_DIR
    os.makedirs(image_dir, exist_ok=True)

    generated_count = 0
    for i in range(num_images):
        prompt = f"{prompt_prefix}{topic}, scene {i + 1}, cinematic, high quality, vertical 9:16"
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
    """Generate still images for image-type scenes. Returns scene index -> path."""
    os.makedirs(image_dir, exist_ok=True)
    paths: dict[int, str] = {}
    for scene in scenes:
        if getattr(scene, "media_type", "image") != "image":
            continue
        out_path = os.path.join(image_dir, f"scene_{scene.index:03d}.png")
        try:
            _request_image(scene.visual_prompt, scene.index, image_dir)
            generated = os.path.join(image_dir, f"scene_{scene.index}.png")
            if os.path.isfile(generated):
                if generated != out_path:
                    os.replace(generated, out_path)
                paths[scene.index] = out_path
        except Exception as exc:
            logger.error("Scene image %d failed: %s", scene.index, exc)
    return paths
