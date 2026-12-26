from __future__ import annotations

import os

from core.logger import get_logger

logger = get_logger(__name__)


def write_placeholder_still(path: str, *, width: int, height: int, label: str) -> str:
    """M3 stub: solid placeholder frame when OpenRouter is not invoked."""
    try:
        from PIL import Image, ImageDraw, ImageFont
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