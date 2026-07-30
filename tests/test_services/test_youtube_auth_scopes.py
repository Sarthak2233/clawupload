"""Tests for YouTube OAuth scope whitelist / token intersection."""

from __future__ import annotations


def test_scopes_for_credentials_keeps_force_ssl():
    from services.youtube.scopes import SCOPES, scopes_for_credentials

    info = {
        "scopes": [
            "https://www.googleapis.com/auth/youtube.upload",
            "https://www.googleapis.com/auth/youtube",
            "https://www.googleapis.com/auth/youtube.force-ssl",
        ]
    }
    chosen = scopes_for_credentials(info)
    assert "https://www.googleapis.com/auth/youtube.force-ssl" in chosen
    assert set(chosen) <= set(SCOPES)
    assert len(chosen) == 3


def test_scopes_for_credentials_strips_analytics():
    from services.youtube.scopes import SCOPES, scopes_for_credentials

    info = {
        "scopes": [
            "https://www.googleapis.com/auth/youtube.upload",
            "https://www.googleapis.com/auth/yt-analytics.readonly",
            "https://www.googleapis.com/auth/youtubepartner",
        ]
    }
    chosen = scopes_for_credentials(info)
    assert "https://www.googleapis.com/auth/youtube.upload" in chosen
    assert "yt-analytics.readonly" not in "".join(chosen)
    # partner may be whitelisted; analytics must never pass through
    assert all("analytics" not in s for s in chosen)
    assert set(chosen) <= set(SCOPES)


def test_scopes_for_credentials_empty_falls_back_to_default():
    from services.youtube.scopes import SCOPES, scopes_for_credentials

    assert scopes_for_credentials({}) == list(SCOPES)
    assert scopes_for_credentials({"scopes": []}) == list(SCOPES)
    assert scopes_for_credentials(
        {"scopes": ["https://www.googleapis.com/auth/yt-analytics.readonly"]}
    ) == list(SCOPES)


def test_scopes_for_credentials_accepts_space_separated_string():
    from services.youtube.scopes import scopes_for_credentials

    info = {
        "scopes": (
            "https://www.googleapis.com/auth/youtube.upload "
            "https://www.googleapis.com/auth/youtube.force-ssl"
        )
    }
    chosen = scopes_for_credentials(info)
    assert "https://www.googleapis.com/auth/youtube.upload" in chosen
    assert "https://www.googleapis.com/auth/youtube.force-ssl" in chosen
