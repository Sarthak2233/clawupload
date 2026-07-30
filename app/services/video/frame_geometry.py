"""Frame size helpers for long/shorts composition (no moviepy dependency)."""

from __future__ import annotations

_DEFAULT_LONG_FRAME = (1920, 1080)


def resolve_frame_size(video_config: dict | None) -> tuple[int, int]:
    """Return (width, height) from pipeline config; default cinematic 16:9."""
    cfg = video_config or {}
    res = cfg.get("resolution") or list(_DEFAULT_LONG_FRAME)
    try:
        width, height = int(res[0]), int(res[1])
    except (TypeError, ValueError, IndexError):
        return _DEFAULT_LONG_FRAME
    if width <= 0 or height <= 0:
        return _DEFAULT_LONG_FRAME
    return width, height


def should_burn_subtitles(video_config: dict | None) -> bool:
    """Long-form defaults to no burned-in captions unless explicitly enabled."""
    cfg = video_config or {}
    return bool(cfg.get("burn_subtitles", False))


def cover_scale(src_w: float, src_h: float, dst_w: float, dst_h: float) -> float:
    """Scale factor so source covers destination (then center-crop)."""
    if src_w <= 0 or src_h <= 0:
        return 1.0
    return max(dst_w / src_w, dst_h / src_h)
