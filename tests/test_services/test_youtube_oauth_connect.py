from unittest.mock import patch
from urllib.parse import parse_qs, urlparse

from services.youtube.oauth_connect import extract_code, start_connect


CLIENT = {
    "installed": {
        "client_id": "client-a.apps.googleusercontent.com",
        "client_secret": "secret-a",
        "redirect_uris": ["http://localhost"],
        "auth_uri": "https://accounts.google.com/o/oauth2/auth",
        "token_uri": "https://oauth2.googleapis.com/token",
    }
}


def test_extract_code_from_redirect_url():
    assert extract_code("plain-code") == "plain-code"
    assert extract_code("http://localhost/?code=abc123&state=s") == "abc123"


def test_start_connect_returns_google_url(tmp_path, monkeypatch):
    monkeypatch.setenv("CLAWUPLOAD_CHANNEL_CREDENTIALS_PATH", str(tmp_path / "creds.json"))
    monkeypatch.setenv("CLAWUPLOAD_CHANNELS_DIR", str(tmp_path / "channels"))
    monkeypatch.setenv("CLAWUPLOAD_YOUTUBE_TOKEN_DIR", str(tmp_path))
    from services.storage.channel_credentials import put_oauth_client

    put_oauth_client("ALPHA", CLIENT)
    started = start_connect("ALPHA")
    parsed = urlparse(started["auth_url"])
    assert parsed.netloc == "accounts.google.com"
    query = parse_qs(parsed.query)
    assert query["client_id"] == ["client-a.apps.googleusercontent.com"]
    assert "youtube.upload" in query["scope"][0]
    assert started["state"]
    assert started["redirect_uri"] == "http://localhost"
