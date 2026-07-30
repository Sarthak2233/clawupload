"""Resolve long-form scene and image counts (CLI > StudioState > defaults)."""

from __future__ import annotations

from typing import Any

MIN_LONG_SCENES = 8
MIN_LONG_IMAGES = 4
DEFAULT_LONG_SCENES = 22
DEFAULT_LONG_IMAGES = 15


class LongSceneCountError(ValueError):
    """Raised when long scene/image counts are invalid."""


def _as_optional_int(value: Any) -> int | None:
    if value is None or value == "":
        return None
    try:
        return int(value)
    except (TypeError, ValueError) as exc:
        raise LongSceneCountError(f"Invalid integer for long scene count: {value!r}") from exc


def resolve_long_scene_counts(
    *,
    cli_scenes: int | None = None,
    cli_images: int | None = None,
    state_scenes: Any = None,
    state_images: Any = None,
    default_scenes: int = DEFAULT_LONG_SCENES,
    default_images: int = DEFAULT_LONG_IMAGES,
) -> tuple[int, int, float]:
    """
    Resolve (num_scenes, num_images, video_clip_ratio).

    Precedence: CLI > StudioState > defaults.
    Enforces mins: scenes >= 8, images >= 4, images <= scenes.
    video_clip_ratio = (num_scenes - num_images) / num_scenes.
    """
    scenes = cli_scenes
    if scenes is None:
        scenes = _as_optional_int(state_scenes)
    if scenes is None:
        scenes = default_scenes

    images = cli_images
    if images is None:
        images = _as_optional_int(state_images)
    if images is None:
        images = default_images

    if scenes < MIN_LONG_SCENES:
        raise LongSceneCountError(
            f"num_scenes must be >= {MIN_LONG_SCENES} (got {scenes})."
        )
    if images < MIN_LONG_IMAGES:
        raise LongSceneCountError(
            f"num_images must be >= {MIN_LONG_IMAGES} (got {images})."
        )
    if images > scenes:
        raise LongSceneCountError(
            f"num_images ({images}) cannot exceed num_scenes ({scenes})."
        )

    video_scenes = scenes - images
    ratio = 0.0 if scenes == 0 else video_scenes / float(scenes)
    return scenes, images, ratio
