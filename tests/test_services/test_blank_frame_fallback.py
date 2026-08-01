"""Tests for solid black blank frame fallback during long/shared composition."""

from __future__ import annotations

import numpy as np


def test_create_blank_frame_clip_long():
    from services.video.composer import _create_blank_frame_clip

    clip = _create_blank_frame_clip(duration=4.0, frame=(1920, 1080))
    assert clip is not None
    if isinstance(clip.duration, (int, float)):
        assert clip.duration == 4.0
        frame = clip.get_frame(0)
        assert frame.shape == (1080, 1920, 3)
        assert np.all(frame == 0)
