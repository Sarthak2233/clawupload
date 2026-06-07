from __future__ import annotations

import logging
from typing import Iterable

from moviepy.editor import TextClip

logger = logging.getLogger(__name__)


def create_positioned_textclip(
    text: str,
    video_clip,
    *,
    style: dict | None = None,
    start: float | None = None,
    duration: float | None = None,
    max_width: int | None = None,
):
    """
    Create a `TextClip` positioned a fixed margin above the bottom of `video_clip`.

    This avoids using MoviePy's fragile string anchors like "bottom" and instead
    measures the rendered text height then computes `y = video_h - bottom_margin - txt_h`.

    Args:
        text: caption text
        video_clip: a MoviePy video clip (must have `.size` or `.w`/`.h`)
        style: dict with keys matching existing callers (font_size, font_color, stroke_color,
               stroke_width, font, text_position, bottom_margin)
        start: optional start time for the clip
        duration: optional duration for the clip
        max_width: override max width for the text block

    Returns:
        A configured `TextClip` with `.set_position(...)` and optional start/duration set.
    """
    style = style or {}
    fontsize = style.get("font_size", 48)
    color = style.get("font_color", "white")
    stroke_color = style.get("stroke_color", "black")
    stroke_width = style.get("stroke_width", 1)
    font = style.get("font", "DejaVu-Sans")
    text_position = style.get("text_position", "center")

    # Defensive size handling: prefer provided max_width, then style, then a sensible default
    max_w = max_width or style.get("max_text_width") or 900

    txt = TextClip(
        text,
        fontsize=fontsize,
        color=color,
        stroke_color=stroke_color,
        stroke_width=stroke_width,
        size=(max_w, None),
        method="caption",
        font=font,
    )

    # moviepy TextClip exposes size as a tuple or attributes; be defensive
    try:
        txt_h = int(txt.size[1])
    except Exception:
        try:
            txt_h = int(txt.h)
        except Exception:
            logger.exception("Unable to determine TextClip height; defaulting to 100")
            txt_h = 100

    try:
        video_w, video_h = video_clip.size
    except Exception:
        # Fall back to attributes
        video_w = getattr(video_clip, "w", 1080)
        video_h = getattr(video_clip, "h", 1920)

    # Bottom margin: prefer explicit config, else 6% of height, with a minimum in px
    bottom_margin = style.get("bottom_margin", max(int(video_h * 0.06), 48))

    # Compute Y position so the text sits above the margin
    y = max(0, int(video_h - bottom_margin - txt_h))

    # X position: allow 'center' or numeric values (left/right handled by MoviePy)
    x = text_position

    # Apply timing if provided
    if start is not None:
        txt = txt.set_start(float(start))
    if duration is not None:
        txt = txt.set_duration(float(duration))

    # set_position accepts tuples like (x, y) where x may be 'center' or a number
    return txt.set_position((x, y))
