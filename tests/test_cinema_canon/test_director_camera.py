import numpy as np
from unittest.mock import MagicMock, patch

from moviepy.editor import ColorClip

from services.video.composer import _image_clip_from_path


def test_movie_static_image_skips_zoom_when_zero_ratio(tmp_path):
    from PIL import Image

    img_path = tmp_path / "still.png"
    Image.new("RGB", (640, 360), (20, 40, 80)).save(img_path)

    with patch("services.video.composer.zoom_in_effect") as mock_zoom:
        clip = _image_clip_from_path(
            str(img_path),
            duration=2.0,
            style_cfg={"zoom_ratio": 0.0, "director_camera_mode": True},
            frame=(640, 360),
            camera_movement="static",
        )
        mock_zoom.assert_not_called()
        clip.close()


def test_director_camera_applies_motion_only_when_requested(tmp_path):
    from PIL import Image

    img_path = tmp_path / "still.png"
    Image.new("RGB", (640, 360), (20, 40, 80)).save(img_path)

    with patch("services.video.composer.zoom_in_effect", side_effect=lambda c, zoom_ratio=0.04: c) as mock_zoom:
        clip = _image_clip_from_path(
            str(img_path),
            duration=2.0,
            style_cfg={"zoom_ratio": 0.0, "director_camera_mode": True},
            frame=(640, 360),
            camera_movement="push_in",
        )
        mock_zoom.assert_called_once()
        clip.close()


def test_shorts_default_still_uses_zoom_when_style_empty(tmp_path):
    from PIL import Image

    img_path = tmp_path / "still.png"
    Image.new("RGB", (360, 640), (10, 10, 10)).save(img_path)

    with patch("services.video.composer.zoom_in_effect", side_effect=lambda c, zoom_ratio=0.04: c) as mock_zoom:
        clip = _image_clip_from_path(str(img_path), duration=2.0, style_cfg={}, frame=(360, 640))
        mock_zoom.assert_called_once()
        clip.close()


def test_effects_zoom_out_and_pan_preserve_frame_size():
    from services.video.effects import pan_effect, zoom_out_effect

    base = ColorClip(size=(320, 180), color=(50, 100, 150), duration=2.0)
    z_out = zoom_out_effect(base, zoom_ratio=0.02)
    pan = pan_effect(base, direction="left", shift_ratio=0.04)
    assert z_out.get_frame(0.5).shape == (180, 320, 3)
    assert pan.get_frame(0.5).shape == (180, 320, 3)
    assert isinstance(pan.get_frame(0.0), np.ndarray)
    z_out.close()
    pan.close()
    base.close()
