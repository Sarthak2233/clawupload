"""Tests for checkpoint image resume readiness helper."""

from __future__ import annotations


def test_images_ready_true_when_enough_files(tmp_path):
    from services.media.image_generator import images_ready

    for i in range(3):
        (tmp_path / f"scene_{i}.jpg").write_bytes(b"x")
    assert images_ready(str(tmp_path), 3) is True
    assert images_ready(str(tmp_path), 2) is True


def test_images_ready_false_when_missing_or_short(tmp_path):
    from services.media.image_generator import images_ready

    assert images_ready(None, 3) is False
    assert images_ready(str(tmp_path / "nope"), 3) is False
    (tmp_path / "scene_0.png").write_bytes(b"x")
    assert images_ready(str(tmp_path), 3) is False


def test_images_ready_ignores_non_image_files(tmp_path):
    from services.media.image_generator import images_ready

    (tmp_path / "notes.txt").write_text("hi")
    (tmp_path / "scene_0.jpeg").write_bytes(b"x")
    assert images_ready(str(tmp_path), 1) is True
    assert images_ready(str(tmp_path), 2) is False
