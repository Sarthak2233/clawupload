"""Pure helpers and tests for long-form frame size and subtitle burn flag."""

from __future__ import annotations

import sys
from unittest.mock import MagicMock


class MockPackage(MagicMock):
    @property
    def __path__(self):
        return []


for name in (
    "googleapiclient",
    "googleapiclient.discovery",
    "googleapiclient.http",
    "google_auth_oauthlib",
    "google_auth_oauthlib.flow",
    "google.oauth2",
    "google.oauth2.credentials",
):
    if name not in sys.modules:
        sys.modules[name] = MockPackage()


def test_resolve_frame_size_from_config():
    from services.video.frame_geometry import resolve_frame_size

    assert resolve_frame_size({"resolution": [1920, 1080]}) == (1920, 1080)
    assert resolve_frame_size({"resolution": [1080, 1920]}) == (1080, 1920)


def test_resolve_frame_size_defaults_to_widescreen():
    from services.video.frame_geometry import resolve_frame_size

    assert resolve_frame_size(None) == (1920, 1080)
    assert resolve_frame_size({}) == (1920, 1080)


def test_cover_scale_picks_larger_axis():
    from services.video.frame_geometry import cover_scale

    assert cover_scale(1080, 1920, 1920, 1080) == max(1920 / 1080, 1080 / 1920)
    assert abs(cover_scale(1280, 720, 1920, 1080) - (1920 / 1280)) < 1e-9


def test_should_burn_subtitles_defaults_false_for_long_config():
    from services.video.frame_geometry import should_burn_subtitles

    assert should_burn_subtitles({"burn_subtitles": False}) is False
    assert should_burn_subtitles({}) is False
    assert should_burn_subtitles({"burn_subtitles": True}) is True


def test_clean_youtube_title_strips_and_caps():
    from services.content.youtube_title import clean_youtube_title, YOUTUBE_TITLE_MAX

    raw = '  "What if dinosaurs ruled forever?"  \n'
    cleaned = clean_youtube_title(raw)
    assert cleaned == "What if dinosaurs ruled forever?"
    assert len(clean_youtube_title("x" * 200)) == YOUTUBE_TITLE_MAX


def test_finalize_long_title_appends_brand_when_fits():
    from services.content.youtube_title import finalize_long_title

    profile = {"title_template": "{topic} | Mind Bending Ideas"}
    title = finalize_long_title("Dinosaurs Never Left", "What If?", profile)
    assert title == "Dinosaurs Never Left | Mind Bending Ideas"


def test_finalize_long_title_skips_brand_when_too_long():
    from services.content.youtube_title import finalize_long_title, YOUTUBE_TITLE_MAX

    profile = {"title_template": "{topic} | Mind Bending Ideas"}
    long_core = "A" * 95
    title = finalize_long_title(long_core, "What If?", profile)
    assert title == long_core[:YOUTUBE_TITLE_MAX]
    assert "Mind Bending" not in title


def test_finalize_long_title_falls_back_to_template():
    from services.content.youtube_title import finalize_long_title

    profile = {"title_template": "{topic} | Documentary"}
    title = finalize_long_title(None, "What If?", profile)
    assert title == "What If? | Documentary"


def test_generate_long_youtube_title_uses_openrouter(monkeypatch):
    from services.content import youtube_title as yt

    def fake_post(*args, **kwargs):
        class Resp:
            def json(self):
                return {
                    "choices": [
                        {"message": {"content": "  The Day Dinosaurs Never Died  "}}
                    ]
                }

        return Resp()

    monkeypatch.setattr(yt.requests, "post", fake_post)
    monkeypatch.setattr(yt, "OPENROUTER_API_KEY", "test-key")
    title = yt.generate_long_youtube_title(
        "A long script about dinosaurs surviving.",
        topic="What If?",
        niche="philosophy",
    )
    assert title == "The Day Dinosaurs Never Died"


def test_generate_long_youtube_title_returns_none_on_failure(monkeypatch):
    from services.content import youtube_title as yt

    def boom(*args, **kwargs):
        raise RuntimeError("network")

    monkeypatch.setattr(yt.requests, "post", boom)
    monkeypatch.setattr(yt, "OPENROUTER_API_KEY", "test-key")
    assert yt.generate_long_youtube_title("script", topic="t") is None


def test_build_upload_metadata_title_override():
    from services.youtube.uploader import build_upload_metadata

    meta = build_upload_metadata(
        "Weak Topic",
        "script body",
        {"title_template": "{topic} | Brand", "tags": ["t"], "category_id": "27"},
        title_override="Strong Documentary Title | Brand",
    )
    assert meta["title"] == "Strong Documentary Title | Brand"
