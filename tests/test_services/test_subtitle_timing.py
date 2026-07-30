"""Tests for sentence-level caption timing and bottom placement."""

from __future__ import annotations

from unittest.mock import MagicMock, patch


def test_split_caption_sentences_handles_punctuation():
    from services.video.subtitles import split_caption_sentences

    text = "Hello world! Next sentence? Final one."
    parts = split_caption_sentences(text)
    assert parts == ["Hello world!", "Next sentence?", "Final one."]


def test_split_caption_sentences_empty_and_whitespace():
    from services.video.subtitles import split_caption_sentences

    assert split_caption_sentences("") == []
    assert split_caption_sentences("   ") == []


def test_build_timed_captions_within_scene_windows():
    from services.video.subtitles import build_timed_captions

    scene_texts = [
        "Short one. Longer second sentence here.",
        "Third scene only.",
    ]
    offsets = [0.0, 10.0]
    durations = [10.0, 5.0]

    caps = build_timed_captions(scene_texts, offsets, durations, total_duration=15.0)

    assert len(caps) == 3
    # First two sentences live in scene 0 window [0, 10)
    assert 0.0 <= caps[0]["start"] < 10.0
    assert 0.0 <= caps[1]["start"] < 10.0
    assert caps[0]["start"] + caps[0]["duration"] <= 10.0 + 1e-6
    assert abs((caps[0]["duration"] + caps[1]["duration"]) - 10.0) < 1e-3
    # Third sentence in scene 1
    assert 10.0 <= caps[2]["start"] < 15.0
    assert abs(caps[2]["duration"] - 5.0) < 1e-3
    assert caps[0]["text"].startswith("Short")
    assert "Longer" in caps[1]["text"]


def test_build_timed_captions_from_long_form_scene_windows():
    """Long-form scenes already have audio_start/duration; captions subdivide each."""
    from services.video.subtitles import build_timed_captions

    scene_texts = [
        "Opening beat. Follow-up detail.",
        "Middle act only here!",
        "Closing line one. Closing line two.",
    ]
    offsets = [0.0, 8.0, 12.0]
    durations = [8.0, 4.0, 6.0]
    total = 18.0

    caps = build_timed_captions(scene_texts, offsets, durations, total)

    assert len(caps) == 5
    # Scene 0 → 2 captions in [0, 8)
    assert all(0.0 <= c["start"] < 8.0 for c in caps[:2])
    assert abs(sum(c["duration"] for c in caps[:2]) - 8.0) < 1e-3
    # Scene 1 → 1 caption in [8, 12)
    assert 8.0 <= caps[2]["start"] < 12.0
    assert abs(caps[2]["duration"] - 4.0) < 1e-3
    # Scene 2 → 2 captions in [12, 18]
    assert all(12.0 <= c["start"] < 18.0 for c in caps[3:])
    assert abs(sum(c["duration"] for c in caps[3:]) - 6.0) < 1e-3


def test_build_timed_captions_fallback_without_offsets():
    from services.video.subtitles import build_timed_captions

    scene_texts = ["Alpha sentence. Beta sentence."]
    caps = build_timed_captions(scene_texts, None, None, total_duration=20.0)

    assert len(caps) == 2
    assert caps[0]["start"] == 0.0
    assert abs(sum(c["duration"] for c in caps) - 20.0) < 1e-3
    assert abs(caps[0]["start"] + caps[0]["duration"] - caps[1]["start"]) < 1e-6


def test_compute_bottom_caption_y_clamps_tall_text():
    from services.video.subtitles import compute_bottom_caption_y

    video_h = 1920
    bottom_margin = 120
    max_band = int(video_h * 0.22)  # ~422
    # Fake a caption taller than the allowed band
    y = compute_bottom_caption_y(
        video_h=video_h,
        txt_h=1600,
        bottom_margin=bottom_margin,
        max_caption_height=max_band,
    )
    # Top of caption must stay within bottom band
    assert y >= video_h - bottom_margin - max_band
    assert y == video_h - bottom_margin - max_band


def test_create_positioned_textclip_pins_to_bottom_band():
    import sys

    fake_txt = MagicMock()
    fake_txt.size = (900, 1500)
    fake_txt.h = 1500
    fake_txt.set_start.return_value = fake_txt
    fake_txt.set_duration.return_value = fake_txt
    fake_txt.set_position.side_effect = lambda pos: setattr(fake_txt, "_pos", pos) or fake_txt

    editor = MagicMock()
    editor.TextClip = MagicMock(return_value=fake_txt)
    sys.modules.setdefault("moviepy", MagicMock())
    with patch.dict(sys.modules, {"moviepy.editor": editor}):
        # Re-import after stubbing so lazy import resolves to our stub
        import importlib
        import services.video.subtitles as subtitles

        importlib.reload(subtitles)

        video = MagicMock()
        video.size = (1080, 1920)

        result = subtitles.create_positioned_textclip(
            "Huge wall of text that would cover the screen",
            video,
            style={"font_size": 60, "bottom_margin": 120, "text_position": "center"},
            start=0.0,
            duration=2.0,
            max_width=980,
        )

    x, y = fake_txt._pos
    assert x == "center"
    # Must remain in lower ~22% band above bottom margin
    assert y >= int(1920 - 120 - 1920 * 0.22) - 1
    assert result is fake_txt
