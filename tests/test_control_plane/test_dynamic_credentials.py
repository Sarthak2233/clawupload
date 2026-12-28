"""Regression tests for dynamic per-channel credential switching."""

from __future__ import annotations

import json
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from control_api.main import app
from services.cinema import llm_orchestrator
from services.content import script_writer, youtube_title
from services.media import music_selector
from services.storage.channel_credentials import (
    apply_channel_credentials,
    clear_applied_channel_env,
    put_openrouter_key,
    put_youtube_token,
)
from utils import openrouter


TOKEN = {
    "token": "access-a",
    "refresh_token": "refresh-a",
    "token_uri": "https://oauth2.googleapis.com/token",
    "client_id": "client-a.apps.googleusercontent.com",
    "client_secret": "secret-a",
    "scopes": ["https://www.googleapis.com/auth/youtube.upload"],
}


def test_openrouter_headers_read_env_dynamically(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "or-first")
    assert openrouter.openrouter_headers()["Authorization"] == "Bearer or-first"

    monkeypatch.setenv("OPENROUTER_API_KEY", "or-second")
    assert openrouter.openrouter_headers()["Authorization"] == "Bearer or-second"


def test_llm_helpers_read_openrouter_key_dynamically(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "or-runtime")
    fake_resp = MagicMock()
    fake_resp.json.return_value = {"choices": [{"message": {"content": "Hello world"}}]}

    captured_headers: list[str] = []

    def fake_post(*args, **kwargs):
        captured_headers.append(kwargs["headers"]["Authorization"])
        return fake_resp

    with patch.object(script_writer.requests, "post", side_effect=fake_post):
        script_writer.write_short_script("topic", "tech", max_seconds=30)
    with patch.object(youtube_title.requests, "post", side_effect=fake_post):
        youtube_title.generate_long_youtube_title("narration", topic="t", niche="n")
    with patch.object(music_selector.requests, "post", side_effect=fake_post):
        music_selector._classify_with_ai("tech script")

    assert captured_headers == [
        "Bearer or-runtime",
        "Bearer or-runtime",
        "Bearer or-runtime",
    ]


def test_cinema_llm_orchestrator_reads_key_dynamically(monkeypatch):
    from services.cinema.duration_budgeter import DurationBudget
    from services.universe.schema import UniverseBible

    monkeypatch.setenv("OPENROUTER_API_KEY", "or-cinema")
    fake_resp = MagicMock()
    fake_resp.json.return_value = {"error": "stop"}
    captured: list[str] = []

    def fake_post(*args, **kwargs):
        captured.append(kwargs["headers"]["Authorization"])
        return fake_resp

    budget = DurationBudget(
        max_duration_seconds=120,
        scene_count=2,
        words_per_scene_ceiling=20,
        transition_buffer_sec=1.5,
    )
    bible = UniverseBible(
        id="u1",
        display_name="U1",
        default_aspect_ratio="16:9",
        style_prefix="",
        schema_version="1",
    )
    with patch.object(llm_orchestrator.requests, "post", side_effect=fake_post):
        llm_orchestrator._request_llm_beat_sheet(
            premise="test",
            budget=budget,
            universe_id="u1",
            characters=["hero"],
            outfits={"hero": "default"},
            bible=bible,
            series_id=None,
        )
    assert captured == ["Bearer or-cinema"]


def test_switch_clears_openrouter_key_when_base_unset(monkeypatch, tmp_path):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.setenv("CLAWUPLOAD_CHANNEL_CREDENTIALS_PATH", str(tmp_path / "creds.json"))
    monkeypatch.setenv("CLAWUPLOAD_CHANNELS_DIR", str(tmp_path / "channels"))
    monkeypatch.setenv("CLAWUPLOAD_YOUTUBE_TOKEN_DIR", str(tmp_path / "tokens"))

    try:
        put_openrouter_key("ALPHA", "or-alpha")
        put_youtube_token("ALPHA", TOKEN)
        apply_channel_credentials("ALPHA")
        import os

        assert os.environ["OPENROUTER_API_KEY"] == "or-alpha"

        put_youtube_token("BETA", TOKEN)
        apply_channel_credentials("BETA")
        assert "OPENROUTER_API_KEY" not in os.environ
    finally:
        clear_applied_channel_env()


def test_activate_channel_validates_name(monkeypatch):
    monkeypatch.setenv("CONTROL_API_BEARER_TOKEN", "test-token")
    c = TestClient(app)
    r = c.put(
        "/v1/channels/active",
        headers={"Authorization": "Bearer test-token"},
        json={"channel": "bad/name!"},
    )
    assert r.status_code == 400


def test_auth_does_not_rewrite_valid_token(monkeypatch, tmp_path):
    from services.youtube import auth

    fake_creds = MagicMock()
    fake_creds.valid = True
    fake_creds.expired = False
    fake_creds.refresh_token = "refresh-a"
    fake_creds.to_json.return_value = json.dumps(TOKEN)

    monkeypatch.setenv("YOUTUBE_ACCESS_TOKEN_JSON_ALPHA", json.dumps(TOKEN))
    with (
        patch.object(auth, "_credentials_from_info", return_value=fake_creds),
        patch.object(auth, "_persist_channel_token") as persist,
        patch("services.control_plane.channel_discovery.apply_runtime_credentials"),
    ):
        auth.get_credentials("ALPHA")
    persist.assert_not_called()
