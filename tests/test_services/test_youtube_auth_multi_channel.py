"""Tests for strict multi-channel YouTube OAuth and API key suffix loading."""

from __future__ import annotations

import json
import os
import pytest


def test_get_available_env_channels(monkeypatch):
    from services.youtube.auth import get_available_env_channels

    for key in list(os.environ):
        if key.startswith("YOUTUBE_ACCESS_TOKEN_JSON_") or key.startswith("DEVELOPER_API_KEY_YOUTUBE_"):
            monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("YOUTUBE_ACCESS_TOKEN_JSON_TECH", "{}")
    monkeypatch.setenv("YOUTUBE_ACCESS_TOKEN_JSON_KIDS", "{}")
    monkeypatch.setenv("DEVELOPER_API_KEY_YOUTUBE_TECH", "api_key_tech")
    monkeypatch.setenv("DEVELOPER_API_KEY_YOUTUBE_TUTORIALS", "api_key_tuts")

    channels = get_available_env_channels()
    assert sorted(channels) == ["KIDS", "TECH", "TUTORIALS"]


def test_load_token_from_env_strict_channel(monkeypatch):
    from services.youtube.auth import _load_token_from_env

    payload = {
        "token": "token_tech_123",
        "refresh_token": "refresh_tech_123",
        "client_id": "client_tech",
        "client_secret": "secret_tech",
    }
    monkeypatch.setenv("YOUTUBE_ACCESS_TOKEN_JSON_TECH", json.dumps(payload))
    monkeypatch.setenv("DEVELOPER_API_KEY_YOUTUBE_TECH", "dev_api_key_tech_456")
    # Set un-suffixed token to ensure strict channel loading does NOT use it
    monkeypatch.setenv("YOUTUBE_ACCESS_TOKEN_JSON", "{\"token\": \"wrong_token\"}")

    token_info = _load_token_from_env(channel="TECH")
    assert token_info is not None
    assert token_info["token"] == "token_tech_123"
    assert token_info["developer_api_key"] == "dev_api_key_tech_456"


def test_load_token_from_env_strict_no_fallback(monkeypatch):
    from services.youtube.auth import _load_token_from_env

    monkeypatch.setenv("YOUTUBE_ACCESS_TOKEN_JSON", "{\"token\": \"default_token\", \"refresh_token\": \"r\"}")
    monkeypatch.delenv("YOUTUBE_ACCESS_TOKEN_JSON_NONEXISTENT", raising=False)

    # Calling with a specific channel when its key is not set must return None (no fallback)
    token_info = _load_token_from_env(channel="NONEXISTENT")
    assert token_info is None


def test_load_token_from_env_uses_active_channel_env(monkeypatch):
    from services.youtube.auth import _load_token_from_env

    payload = {
        "token": "token_active_kids",
        "refresh_token": "refresh_kids",
    }
    monkeypatch.setenv("CLAWUPLOAD_ACTIVE_CHANNEL", "KIDS")
    monkeypatch.setenv("YOUTUBE_ACCESS_TOKEN_JSON_KIDS", json.dumps(payload))

    token_info = _load_token_from_env()
    assert token_info is not None
    assert token_info["token"] == "token_active_kids"


def test_load_token_from_file_env_strict_channel(monkeypatch, tmp_path):
    from services.youtube.auth import _load_token_from_file_env

    payload_tech = {"token": "file_token_tech", "refresh_token": "r_tech"}
    tech_file = tmp_path / "youtube_token_TECH.json"
    tech_file.write_text(json.dumps(payload_tech), encoding="utf-8")

    monkeypatch.setenv("YOUTUBE_TOKEN_FILE_TECH", str(tech_file))

    token_info = _load_token_from_file_env(channel="TECH")
    assert token_info is not None
    assert token_info["token"] == "file_token_tech"

    # Ensure strict mode: when requesting a channel without its own file, do not fall back to un-suffixed YOUTUBE_TOKEN_FILE
    default_file = tmp_path / "youtube_token.json"
    default_file.write_text(json.dumps({"token": "default_file_token", "refresh_token": "r_def"}), encoding="utf-8")
    monkeypatch.setenv("YOUTUBE_TOKEN_FILE", str(default_file))
    assert _load_token_from_file_env(channel="MISSING_CHANNEL") is None

