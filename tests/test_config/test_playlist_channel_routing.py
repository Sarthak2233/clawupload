"""Tests for channel-keyed shorts playlist routing."""

from __future__ import annotations


def test_get_playlist_for_channel_tech():
    from core.config import get_playlist_for_channel

    profile = get_playlist_for_channel("TECH")
    assert profile is not None
    assert profile.get("channel") == "TECH"
    assert profile.get("pipeline") == "shorts_idea"


def test_get_playlist_for_channel_case_insensitive():
    from core.config import get_playlist_for_channel

    a = get_playlist_for_channel("tech")
    b = get_playlist_for_channel("TECH")
    assert a is not None and b is not None
    assert a.get("channel") == b.get("channel") == "TECH"


def test_get_all_shorts_channels():
    from core.config import get_all_shorts_channels

    channels = get_all_shorts_channels()
    assert "TECH" in channels


def test_get_shorts_idea_pipeline_config_has_916():
    from core.config import get_shorts_idea_pipeline_config

    cfg = get_shorts_idea_pipeline_config()
    assert cfg.get("video_aspect_ratio") == "9:16"
    assert cfg.get("resolution") == [1080, 1920]
    assert cfg.get("burn_subtitles") is True
    assert cfg.get("max_duration_seconds") == 180
