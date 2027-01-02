import json

import pytest

from services.storage.channel_credentials import (
    apply_channel_credentials,
    put_oauth_client,
    put_openrouter_key,
    put_youtube_token,
    redacted_status,
    resolve_openrouter_key,
    resolve_youtube_token,
)


CLIENT = {
    "installed": {
        "client_id": "client-a.apps.googleusercontent.com",
        "client_secret": "secret-a",
        "redirect_uris": ["http://localhost"],
        "auth_uri": "https://accounts.google.com/o/oauth2/auth",
        "token_uri": "https://oauth2.googleapis.com/token",
    }
}

TOKEN_A = {
    "token": "access-a",
    "refresh_token": "refresh-a",
    "token_uri": "https://oauth2.googleapis.com/token",
    "client_id": "client-a.apps.googleusercontent.com",
    "client_secret": "secret-a",
    "scopes": ["https://www.googleapis.com/auth/youtube.upload"],
}

TOKEN_B = {
    "token": "access-b",
    "refresh_token": "refresh-b",
    "token_uri": "https://oauth2.googleapis.com/token",
    "client_id": "client-b.apps.googleusercontent.com",
    "client_secret": "secret-b",
    "scopes": ["https://www.googleapis.com/auth/youtube.upload"],
}


@pytest.fixture(autouse=True)
def _clear_applied_env():
    yield
    from services.storage.channel_credentials import clear_applied_channel_env

    clear_applied_channel_env()


def _isolate(tmp_path, monkeypatch):
    store = tmp_path / "channel_credentials.json"
    monkeypatch.setenv("CLAWUPLOAD_CHANNEL_CREDENTIALS_PATH", str(store))
    monkeypatch.setenv("CLAWUPLOAD_CHANNELS_DIR", str(tmp_path / "channels"))
    monkeypatch.setenv("CLAWUPLOAD_YOUTUBE_TOKEN_DIR", str(tmp_path))
    monkeypatch.setenv("CLAWUPLOAD_TOPICS_DIR", str(tmp_path / "topics"))
    monkeypatch.delenv("YOUTUBE_ACCESS_TOKEN_JSON_ALPHA", raising=False)
    monkeypatch.delenv("YOUTUBE_ACCESS_TOKEN_JSON_BETA", raising=False)
    return store


def test_store_client_token_and_redact(tmp_path, monkeypatch):
    store = _isolate(tmp_path, monkeypatch)
    put_oauth_client("alpha", CLIENT)
    put_youtube_token("ALPHA", TOKEN_A)
    put_openrouter_key("alpha", "or-alpha")

    status = redacted_status("alpha")
    assert status["channel"] == "ALPHA"
    assert status["oauth_client_present"] is True
    assert status["youtube_token_present"] is True
    assert status["youtube_refreshable"] is True
    assert status["openrouter_present"] is True
    dumped = json.dumps(status)
    assert "secret-a" not in dumped
    assert "refresh-a" not in dumped
    assert "or-alpha" not in dumped
    folder = tmp_path / "channels" / "ALPHA"
    assert (folder / "client_secrets.json").is_file()
    assert (folder / "youtube_token.json").is_file()
    assert (folder / "openrouter.key").read_text(encoding="utf-8") == "or-alpha"
    assert "secret-a" in (folder / "client_secrets.json").read_text(encoding="utf-8")
    assert "refresh-a" in (folder / "youtube_token.json").read_text(encoding="utf-8")


def test_replace_oauth_client(tmp_path, monkeypatch):
    _isolate(tmp_path, monkeypatch)
    put_oauth_client("ALPHA", CLIENT)
    replacement = {
        "installed": {
            **CLIENT["installed"],
            "client_secret": "secret-replaced",
        }
    }
    put_oauth_client("ALPHA", replacement)
    status = redacted_status("ALPHA")
    assert status["oauth_client_present"] is True
    from services.storage.channel_credentials import resolve_oauth_client

    assert resolve_oauth_client("ALPHA")["installed"]["client_secret"] == "secret-replaced"


def test_channel_records_do_not_leak(tmp_path, monkeypatch):
    _isolate(tmp_path, monkeypatch)
    monkeypatch.setenv("OPENROUTER_API_KEY", "or-env")
    put_youtube_token("ALPHA", TOKEN_A)
    put_openrouter_key("ALPHA", "or-alpha")
    put_youtube_token("BETA", TOKEN_B)
    put_openrouter_key("BETA", "or-beta")

    assert resolve_youtube_token("ALPHA")["refresh_token"] == "refresh-a"
    assert resolve_youtube_token("BETA")["refresh_token"] == "refresh-b"
    assert resolve_openrouter_key("ALPHA") == "or-alpha"
    assert resolve_openrouter_key("BETA") == "or-beta"

    apply_channel_credentials("BETA")
    import os

    assert os.environ["OPENROUTER_API_KEY"] == "or-beta"
    assert os.environ["YOUTUBE_ACCESS_TOKEN_JSON_BETA"]
    assert "refresh-a" not in os.environ.get("YOUTUBE_ACCESS_TOKEN_JSON_BETA", "")


def test_env_fallback_only_when_record_missing(tmp_path, monkeypatch):
    _isolate(tmp_path, monkeypatch)
    monkeypatch.setenv("OPENROUTER_API_KEY", "or-env")
    monkeypatch.setenv("YOUTUBE_ACCESS_TOKEN_JSON_ALPHA", json.dumps(TOKEN_A))
    put_youtube_token("ALPHA", TOKEN_B)
    put_openrouter_key("ALPHA", "or-alpha")

    assert resolve_youtube_token("ALPHA")["refresh_token"] == "refresh-b"
    assert resolve_openrouter_key("ALPHA") == "or-alpha"
    assert resolve_youtube_token("BETA") is None
    assert resolve_openrouter_key("BETA") == "or-env"


def test_current_setup_falls_back_to_env_and_root_files(tmp_path, monkeypatch):
    _isolate(tmp_path, monkeypatch)
    monkeypatch.setenv("OPENROUTER_API_KEY", "or-env")
    monkeypatch.setenv("YOUTUBE_ACCESS_TOKEN_JSON_TOPICSDIGEST", json.dumps(TOKEN_A))
    root_client = tmp_path / "client_secrets.json"
    root_client.write_text(json.dumps(CLIENT), encoding="utf-8")
    monkeypatch.setattr(
        "services.storage.channel_credentials._PROJECT_ROOT",
        tmp_path,
    )
    from services.storage.channel_credentials import resolve_oauth_client

    assert resolve_youtube_token("TOPICSDIGEST")["refresh_token"] == "refresh-a"
    assert resolve_openrouter_key("TOPICSDIGEST") == "or-env"
    assert resolve_oauth_client("TOPICSDIGEST")["installed"]["client_id"] == CLIENT["installed"]["client_id"]


def test_new_channel_folder_does_not_overwrite_existing(tmp_path, monkeypatch):
    _isolate(tmp_path, monkeypatch)
    put_oauth_client("TOPICSDIGEST", CLIENT)
    put_youtube_token("TOPICSDIGEST", TOKEN_A)
    from services.storage.channel_credentials import create_channel

    create_channel("KIDS")
    put_oauth_client("KIDS", {"installed": {**CLIENT["installed"], "client_secret": "secret-kids"}})
    put_youtube_token("KIDS", TOKEN_B)

    digest = tmp_path / "channels" / "TOPICSDIGEST"
    kids = tmp_path / "channels" / "KIDS"
    assert (digest / "youtube_token.json").is_file()
    assert (kids / "youtube_token.json").is_file()
    assert resolve_youtube_token("TOPICSDIGEST")["refresh_token"] == "refresh-a"
    assert resolve_youtube_token("KIDS")["refresh_token"] == "refresh-b"
    assert (tmp_path / "topics" / "shorts_KIDS.txt").is_file()


def test_migrate_current_setup_into_channel_folder(tmp_path, monkeypatch):
    _isolate(tmp_path, monkeypatch)
    monkeypatch.setenv("YOUTUBE_ACCESS_TOKEN_JSON_TOPICSDIGEST", json.dumps(TOKEN_A))
    monkeypatch.setattr("services.storage.channel_credentials._PROJECT_ROOT", tmp_path)
    (tmp_path / "client_secrets.json").write_text(json.dumps(CLIENT), encoding="utf-8")
    from services.storage.channel_credentials import migrate_channel_folder

    migrate_channel_folder("TOPICSDIGEST")
    folder = tmp_path / "channels" / "TOPICSDIGEST"
    assert (folder / "client_secrets.json").is_file()
    assert (folder / "youtube_token.json").is_file()
    assert resolve_youtube_token("TOPICSDIGEST")["refresh_token"] == "refresh-a"


def test_new_channel_does_not_inherit_root_client(tmp_path, monkeypatch):
    _isolate(tmp_path, monkeypatch)
    monkeypatch.setattr("services.storage.channel_credentials._PROJECT_ROOT", tmp_path)
    (tmp_path / "client_secrets.json").write_text(json.dumps(CLIENT), encoding="utf-8")
    from services.storage.channel_credentials import create_channel, resolve_oauth_client

    create_channel("KIDS")
    assert resolve_oauth_client("KIDS") is None
    assert resolve_oauth_client("TOPICSDIGEST")["installed"]["client_id"] == CLIENT["installed"]["client_id"]


def test_switch_loads_only_that_channel_folder(tmp_path, monkeypatch):
    _isolate(tmp_path, monkeypatch)
    monkeypatch.setenv("OPENROUTER_API_KEY", "or-env")
    monkeypatch.setenv("YOUTUBE_ACCESS_TOKEN_JSON_TOPICSDIGEST", json.dumps(TOKEN_A))
    put_oauth_client("KIDS", {"installed": {**CLIENT["installed"], "client_secret": "secret-kids"}})
    put_youtube_token("KIDS", TOKEN_B)
    put_openrouter_key("KIDS", "or-kids")

    apply_channel_credentials("KIDS")
    import os

    assert os.environ["OPENROUTER_API_KEY"] == "or-kids"
    assert "refresh-b" in os.environ.get("YOUTUBE_ACCESS_TOKEN_JSON_KIDS", "")
    assert "refresh-a" not in os.environ.get("YOUTUBE_ACCESS_TOKEN_JSON_KIDS", "")
    assert resolve_youtube_token("KIDS")["refresh_token"] == "refresh-b"
    assert resolve_youtube_token("TOPICSDIGEST")["refresh_token"] == "refresh-a"


def test_channel_env_json_and_isolated_process_env(tmp_path, monkeypatch):
    _isolate(tmp_path, monkeypatch)
    from services.storage.channel_credentials import (
        ChannelCredentialError,
        build_channel_process_env,
        delete_channel_env_key,
        put_channel_env,
        resolve_channel_env,
    )

    monkeypatch.setenv("YOUTUBE_ACCESS_TOKEN_JSON", json.dumps(TOKEN_A))
    monkeypatch.setenv("YOUTUBE_ACCESS_TOKEN_JSON_ALPHA", json.dumps(TOKEN_A))
    put_youtube_token("BETA", TOKEN_B)
    put_openrouter_key("BETA", "or-beta")
    put_channel_env("BETA", {"CUSTOM_FLAG": "beta-only", "VOICE_PRESET": "calm"})

    assert resolve_channel_env("BETA") == {"CUSTOM_FLAG": "beta-only", "VOICE_PRESET": "calm"}
    assert "CUSTOM_FLAG" in redacted_status("BETA")["env_keys"]

    with pytest.raises(ChannelCredentialError):
        put_channel_env("BETA", {"PATH": "/evil"})
    with pytest.raises(ChannelCredentialError):
        put_channel_env("BETA", {"CONTROL_API_BEARER_TOKEN": "nope"})

    beta_env = build_channel_process_env("BETA")
    assert beta_env["CLAWUPLOAD_ACTIVE_CHANNEL"] == "BETA"
    assert beta_env["CLAWUPLOAD_CHANNEL_SCOPE"] == "BETA"
    assert beta_env["OPENROUTER_API_KEY"] == "or-beta"
    assert beta_env["CUSTOM_FLAG"] == "beta-only"
    assert "YOUTUBE_ACCESS_TOKEN_JSON" not in beta_env
    assert "YOUTUBE_ACCESS_TOKEN_JSON_ALPHA" not in beta_env
    assert "refresh-b" in beta_env["YOUTUBE_ACCESS_TOKEN_JSON_BETA"]

    delete_channel_env_key("BETA", "VOICE_PRESET")
    assert resolve_channel_env("BETA") == {"CUSTOM_FLAG": "beta-only"}
