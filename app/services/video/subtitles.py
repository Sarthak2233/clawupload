"""Burnt-in caption helpers: sentence timing and bottom-safe TextClip placement."""

from __future__ import annotations

import logging
import re
from typing import Any

logger = logging.getLogger(__name__)

# Maximum fraction of frame height a caption block may occupy (bottom band).
DEFAULT_MAX_CAPTION_HEIGHT_RATIO = 0.22


def split_caption_sentences(text: str) -> list[str]:
    """Split narration into sentence-sized caption units."""
    if not text or not text.strip():
        return []
    parts = re.split(r"(?<=[.!?])\s+", text.strip())
    return [p.strip() for p in parts if p and p.strip()]


def _word_count(text: str) -> int:
    return max(1, len(text.split()))


def _allocate_proportional(
    units: list[str],
    window_start: float,
    window_duration: float,
) -> list[dict[str, Any]]:
    """Allocate caption start/duration by word weight inside a time window."""
    if not units or window_duration <= 0:
        return []

    weights = [_word_count(u) for u in units]
    total_w = sum(weights)
    captions: list[dict[str, Any]] = []
    cursor = window_start
    remaining = window_duration

    for i, (unit, weight) in enumerate(zip(units, weights)):
        if i == len(units) - 1:
            dur = remaining
        else:
            dur = window_duration * (weight / total_w)
            remaining -= dur
        captions.append({"text": unit, "start": cursor, "duration": max(dur, 0.05)})
        cursor += dur

    return captions


def build_timed_captions(
    scene_texts: list[str],
    scene_offsets: list[float] | None,
    scene_durations: list[float] | None,
    total_duration: float,
) -> list[dict[str, Any]]:
    """
    Build sentence-level captions timed to scene audio windows.

    When offsets/durations are missing, treat all scene text as one window
    spanning [0, total_duration].
    """
    if not scene_texts or total_duration <= 0:
        return []

    has_windows = (
        scene_offsets is not None
        and scene_durations is not None
        and len(scene_offsets) == len(scene_texts)
        and len(scene_durations) == len(scene_texts)
    )

    if not has_windows:
        joined = " ".join(t for t in scene_texts if t)
        units = split_caption_sentences(joined)
        return _allocate_proportional(units, 0.0, float(total_duration))

    if scene_offsets is None or scene_durations is None:
        return []

    captions: list[dict[str, Any]] = []
    for text, offset, duration in zip(scene_texts, scene_offsets, scene_durations):
        units = split_caption_sentences(text)
        if not units and text and text.strip():
            units = [text.strip()]
        captions.extend(_allocate_proportional(units, float(offset), float(duration)))
    return captions


def compute_bottom_caption_y(
    video_h: int,
    txt_h: int,
    bottom_margin: int,
    max_caption_height: int | None = None,
) -> int:
    """
    Y coordinate for the top of a caption so it sits in the bottom safe band.

    Tall captions are clamped so they cannot climb into the upper frame.
    """
    if max_caption_height is None:
        max_caption_height = max(int(video_h * DEFAULT_MAX_CAPTION_HEIGHT_RATIO), 1)
    effective_h = min(max(int(txt_h), 1), int(max_caption_height))
    return max(0, int(video_h) - int(bottom_margin) - effective_h)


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
    Create a `TextClip` pinned to the bottom safe area of `video_clip`.

    Horizontal position uses style `text_position` (typically "center").
    Vertical position is always bottom-banded and height-clamped.
    """
    # Lazy import so pure timing helpers are testable without MoviePy installed.
    from moviepy.editor import TextClip

    style = style or {}
    fontsize = style.get("font_size", 48)
    color = style.get("font_color", "white")
    stroke_color = style.get("stroke_color", "black")
    stroke_width = style.get("stroke_width", 1)
    font = style.get("font", "DejaVu-Sans")
    # X only — vertical is always bottom-banded regardless of "center"/"bottom" label.
    x = style.get("text_position", "center")
    if x == "bottom":
        x = "center"

    max_w = max_width or style.get("max_text_width") or 900

    try:
        _video_w, video_h = video_clip.size
    except Exception:
        _video_w = getattr(video_clip, "w", 1080)
        video_h = getattr(video_clip, "h", 1920)

    video_h = int(video_h)
    max_caption_h = max(int(video_h * DEFAULT_MAX_CAPTION_HEIGHT_RATIO), 1)
    bottom_margin = style.get("bottom_margin", max(int(video_h * 0.08), 96))

    txt = TextClip(
        text,
        fontsize=fontsize,
        color=color,
        stroke_color=stroke_color,
        stroke_width=stroke_width,
        size=(max_w, max_caption_h),
        method="caption",
        font=font,
    )

    try:
        txt_h = int(txt.size[1])
    except Exception:
        try:
            txt_h = int(txt.h)
        except Exception:
            logger.exception("Unable to determine TextClip height; defaulting to 100")
            txt_h = 100

    y = compute_bottom_caption_y(
        video_h=video_h,
        txt_h=txt_h,
        bottom_margin=int(bottom_margin),
        max_caption_height=max_caption_h,
    )

    if start is not None:
        txt = txt.set_start(float(start))
    if duration is not None:
        txt = txt.set_duration(float(duration))

    return txt.set_position((x, y))
