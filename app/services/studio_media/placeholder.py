from __future__ import annotations

import os

from core.logger import get_logger
from services.video.frame_geometry import resolve_frame_size

logger = get_logger(__name__)


def write_placeholder_still(path: str, *, width: int, height: int, label: str) -> str:
    """Solid placeholder frame when OpenRouter or ComfyUI is not used."""
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        with open(path, "wb") as f:
            f.write(b"\x89PNG\r\n\x1a\n")
        return path

    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    img = Image.new("RGB", (width, height), color=(12, 18, 32))
    draw = ImageDraw.Draw(img)
    text = (label or "scene")[:80]
    draw.text((40, height // 2), text, fill=(0, 220, 255))
    img.save(path)
    logger.info("Wrote placeholder still %s", path)
    return path


class PlaceholderVisualBackend:
    """MVP placeholder frames (offline / missing keys)."""

    def generate_still(
        self,
        prompt: str,
        *,
        aspect_ratio: str,
        refs: list[str],
        output_path: str,
        video_config: dict | None = None,
    ) -> str:
        cfg = dict(video_config or {})
        cfg.setdefault("aspect_ratio", aspect_ratio)
        w, h = resolve_frame_size(cfg)
        return write_placeholder_still(output_path, width=w, height=h, label=prompt[:60])

    def generate_clip(
        self,
        prompt: str,
        *,
        aspect_ratio: str,
        duration_sec: float,
        output_path: str,
        still_path: str | None = None,
        video_config: dict | None = None,
        **_: object,
    ) -> str:
        return self.generate_still(
            prompt,
            aspect_ratio=aspect_ratio,
            refs=[],
            output_path=output_path.replace(".mp4", ".png") if output_path.endswith(".mp4") else output_path,
            video_config={"aspect_ratio": aspect_ratio},
        )