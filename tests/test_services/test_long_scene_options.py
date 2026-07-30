"""Tests for long-form scene/image count resolution."""

from __future__ import annotations

import pytest


def test_defaults_and_ratio():
    from utils.long_scene_options import resolve_long_scene_counts

    scenes, images, ratio = resolve_long_scene_counts()
    assert scenes == 22
    assert images == 15
    assert abs(ratio - (7 / 22)) < 1e-9


def test_cli_overrides_state():
    from utils.long_scene_options import resolve_long_scene_counts

    scenes, images, ratio = resolve_long_scene_counts(
        cli_scenes=12,
        cli_images=8,
        state_scenes=22,
        state_images=15,
    )
    assert (scenes, images) == (12, 8)
    assert abs(ratio - (4 / 12)) < 1e-9


def test_state_used_when_cli_absent():
    from utils.long_scene_options import resolve_long_scene_counts

    scenes, images, ratio = resolve_long_scene_counts(
        state_scenes=10,
        state_images=6,
    )
    assert (scenes, images) == (10, 6)
    assert abs(ratio - 0.4) < 1e-9


def test_rejects_below_min_scenes():
    from utils.long_scene_options import LongSceneCountError, resolve_long_scene_counts

    with pytest.raises(LongSceneCountError, match="num_scenes"):
        resolve_long_scene_counts(cli_scenes=7, cli_images=4)


def test_rejects_below_min_images():
    from utils.long_scene_options import LongSceneCountError, resolve_long_scene_counts

    with pytest.raises(LongSceneCountError, match="num_images"):
        resolve_long_scene_counts(cli_scenes=10, cli_images=3)


def test_rejects_images_above_scenes():
    from utils.long_scene_options import LongSceneCountError, resolve_long_scene_counts

    with pytest.raises(LongSceneCountError, match="cannot exceed"):
        resolve_long_scene_counts(cli_scenes=8, cli_images=9)


def test_all_images_zero_video_ratio():
    from utils.long_scene_options import resolve_long_scene_counts

    scenes, images, ratio = resolve_long_scene_counts(cli_scenes=8, cli_images=8)
    assert (scenes, images, ratio) == (8, 8, 0.0)


def test_build_scenes_honors_exact_num_images():
    from services.content.scene_builder import build_scenes

    scenes = build_scenes(
        "One. Two. Three. Four. Five. Six. Seven. Eight. Nine. Ten. Eleven. Twelve.",
        12,
        num_images=8,
        video_clip_ratio=0.99,
    )
    assert len(scenes) == 12
    assert sum(1 for s in scenes if s.media_type == "image") == 8
    assert sum(1 for s in scenes if s.media_type == "video") == 4
