import json
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from control_api.main import app

AUTH = {"Authorization": "Bearer test-token"}

CLIENT = {
    "installed": {
        "client_id": "client-a.apps.googleusercontent.com",
        "client_secret": "secret-a",
        "redirect_uris": ["http://localhost"],
        "auth_uri": "https://accounts.google.com/o/oauth2/auth",
        "token_uri": "https://oauth2.googleapis.com/token",
    }
}

TOKEN = {
    "token": "access-a",
    "refresh_token": "refresh-a",
    "token_uri": "https://oauth2.googleapis.com/token",
    "client_id": "client-a.apps.googleusercontent.com",
    "client_secret": "secret-a",
    "scopes": ["https://www.googleapis.com/auth/youtube.upload"],
}


@pytest.fixture(autouse=True)
def _clear_applied_env():
    yield
    from services.storage.channel_credentials import clear_applied_channel_env

    clear_applied_channel_env()


def _client(monkeypatch, tmp_path):
    monkeypatch.setenv("CONTROL_API_BEARER_TOKEN", "test-token")
    monkeypatch.setenv("CLAWUPLOAD_CHANNEL_CREDENTIALS_PATH", str(tmp_path / "channel_credentials.json"))
    monkeypatch.setenv("CLAWUPLOAD_CHANNELS_DIR", str(tmp_path / "channels"))
    monkeypatch.setenv("CLAWUPLOAD_YOUTUBE_TOKEN_DIR", str(tmp_path))
    monkeypatch.setenv("CLAWUPLOAD_TOPICS_DIR", str(tmp_path / "topics"))
    return TestClient(app)


def test_credentials_get_requires_bearer(monkeypatch, tmp_path):
    c = _client(monkeypatch, tmp_path)
    r = c.get("/v1/channels/ALPHA/credentials")
    assert r.status_code == 401


def test_upload_client_and_redacted_get(monkeypatch, tmp_path):
    c = _client(monkeypatch, tmp_path)
    r = c.put(
        "/v1/channels/ALPHA/oauth-client",
        headers=AUTH,
        json={"client": CLIENT},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["oauth_client_present"] is True
    dumped = json.dumps(body)
    assert "secret-a" not in dumped

    g = c.get("/v1/channels/ALPHA/credentials", headers=AUTH)
    assert g.status_code == 200
    assert "secret-a" not in json.dumps(g.json())
    assert g.json()["channel"] == "ALPHA"


def test_replace_client_file(monkeypatch, tmp_path):
    c = _client(monkeypatch, tmp_path)
    c.put("/v1/channels/ALPHA/oauth-client", headers=AUTH, json={"client": CLIENT})
    replaced = {"installed": {**CLIENT["installed"], "client_secret": "secret-new"}}
    r = c.put("/v1/channels/ALPHA/oauth-client", headers=AUTH, json={"client": replaced})
    assert r.status_code == 200
    from services.storage.channel_credentials import resolve_oauth_client

    assert resolve_oauth_client("ALPHA")["installed"]["client_secret"] == "secret-new"


def test_connect_and_complete_saves_token(monkeypatch, tmp_path):
    c = _client(monkeypatch, tmp_path)
    c.put("/v1/channels/ALPHA/oauth-client", headers=AUTH, json={"client": CLIENT})

    with patch(
        "services.youtube.oauth_connect.build_authorization_url",
        return_value={
            "auth_url": "https://accounts.google.com/o/oauth2/auth?state=abc",
            "state": "abc",
            "redirect_uri": "http://localhost",
        },
    ):
        started = c.post("/v1/channels/ALPHA/youtube/connect", headers=AUTH)
    assert started.status_code == 200
    assert started.json()["auth_url"].startswith("https://accounts.google.com/")

    with patch(
        "services.youtube.oauth_connect.exchange_code",
        return_value=TOKEN,
    ):
        done = c.post(
            "/v1/channels/ALPHA/youtube/complete",
            headers=AUTH,
            json={"code": "http://localhost/?code=xyz&state=abc", "state": "abc"},
        )
    assert done.status_code == 200
    assert done.json()["youtube_token_present"] is True
    assert "refresh-a" not in json.dumps(done.json())

    from services.storage.channel_credentials import resolve_youtube_token

    assert resolve_youtube_token("ALPHA")["refresh_token"] == "refresh-a"
    assert (tmp_path / "youtube_token_ALPHA.json").is_file()
    assert (tmp_path / "channels" / "ALPHA" / "youtube_token.json").is_file()


def test_channel_b_does_not_use_channel_a_token(monkeypatch, tmp_path):
    c = _client(monkeypatch, tmp_path)
    from services.storage.channel_credentials import put_youtube_token

    put_youtube_token("ALPHA", TOKEN)
    from services.control_plane.channel_discovery import channel_oauth_ready

    monkeypatch.delenv("YOUTUBE_ACCESS_TOKEN_JSON_BETA", raising=False)
    assert channel_oauth_ready("ALPHA") is True
    assert channel_oauth_ready("BETA") is False


def test_create_channel_and_list(monkeypatch, tmp_path):
    c = _client(monkeypatch, tmp_path)
    r = c.post("/v1/channels", headers=AUTH, json={"channel": "KIDS"})
    assert r.status_code == 200
    assert r.json()["channel"] == "KIDS"
    listed = c.get("/v1/channels", headers=AUTH)
    assert listed.status_code == 200
    assert "KIDS" in listed.json()["channels"]
    assert (tmp_path / "channels" / "KIDS").is_dir()
    assert (tmp_path / "topics" / "shorts_KIDS.txt").is_file()
    dumped = json.dumps(listed.json())
    assert "secret" not in dumped


def test_switch_applies_only_selected_channel_credentials(monkeypatch, tmp_path):
    c = _client(monkeypatch, tmp_path)
    from services.storage.channel_credentials import put_openrouter_key, put_youtube_token

    put_youtube_token("TOPICSDIGEST", TOKEN)
    put_openrouter_key("TOPICSDIGEST", "or-digest")
    kids_token = {**TOKEN, "refresh_token": "refresh-kids", "token": "access-kids"}
    put_youtube_token("KIDS", kids_token)
    put_openrouter_key("KIDS", "or-kids")

    monkeypatch.setattr("core.state.state.set", lambda *_args, **_kwargs: None)
    switched = c.put("/v1/channels/active", headers=AUTH, json={"channel": "KIDS"})
    assert switched.status_code == 200
    assert switched.json()["active_channel"] == "KIDS"

    import os

    assert os.environ["OPENROUTER_API_KEY"] == "or-kids"
    assert "refresh-kids" in os.environ.get("YOUTUBE_ACCESS_TOKEN_JSON_KIDS", "")
    assert "refresh-a" not in os.environ.get("YOUTUBE_ACCESS_TOKEN_JSON_KIDS", "")
