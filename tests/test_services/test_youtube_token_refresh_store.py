from unittest.mock import MagicMock, patch

from services.storage.channel_credentials import put_oauth_client, put_youtube_token, resolve_youtube_token


CLIENT = {
    "installed": {
        "client_id": "client-a.apps.googleusercontent.com",
        "client_secret": "secret-a",
        "redirect_uris": ["http://localhost"],
        "auth_uri": "https://accounts.google.com/o/oauth2/auth",
        "token_uri": "https://oauth2.googleapis.com/token",
    }
}

EXPIRED = {
    "token": "old-access",
    "refresh_token": "refresh-a",
    "token_uri": "https://oauth2.googleapis.com/token",
    "client_id": "client-a.apps.googleusercontent.com",
    "client_secret": "secret-a",
    "scopes": ["https://www.googleapis.com/auth/youtube.upload"],
    "expiry": "2000-01-01T00:00:00Z",
}


def test_refresh_writes_new_token_to_channel_record(tmp_path, monkeypatch):
    monkeypatch.setenv("CLAWUPLOAD_CHANNEL_CREDENTIALS_PATH", str(tmp_path / "creds.json"))
    monkeypatch.setenv("CLAWUPLOAD_CHANNELS_DIR", str(tmp_path / "channels"))
    monkeypatch.setenv("CLAWUPLOAD_YOUTUBE_TOKEN_DIR", str(tmp_path))
    monkeypatch.setenv("CLAWUPLOAD_ACTIVE_CHANNEL", "ALPHA")
    put_oauth_client("ALPHA", CLIENT)
    put_youtube_token("ALPHA", EXPIRED)

    creds = MagicMock()
    creds.valid = False
    creds.expired = True
    creds.refresh_token = "refresh-a"
    creds.to_json.return_value = (
        '{"token":"new-access","refresh_token":"refresh-a","client_id":"client-a.apps.googleusercontent.com",'
        '"client_secret":"secret-a","token_uri":"https://oauth2.googleapis.com/token",'
        '"scopes":["https://www.googleapis.com/auth/youtube.upload"]}'
    )

    with (
        patch("services.youtube.auth.Credentials.from_authorized_user_info", return_value=creds),
        patch("services.youtube.auth.Request"),
    ):
        from services.youtube.auth import get_credentials

        get_credentials(channel="ALPHA")

    creds.refresh.assert_called_once()
    stored = resolve_youtube_token("ALPHA")
    assert stored["token"] == "new-access"
    assert stored["refresh_token"] == "refresh-a"
