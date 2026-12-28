from services.control_plane.channel_discovery import (
    channel_oauth_ready,
    discover_channels,
    resolve_active_channel,
)


def test_discover_merges_folders_and_env(tmp_path, monkeypatch):
    monkeypatch.setenv("CLAWUPLOAD_CHANNELS_DIR", str(tmp_path / "channels"))
    monkeypatch.setenv("CLAWUPLOAD_CHANNEL_CREDENTIALS_PATH", str(tmp_path / "channel_credentials.json"))
    monkeypatch.setenv("YOUTUBE_ACCESS_TOKEN_JSON_TECH", '{"token":"x"}')
    (tmp_path / "channels" / "KIDS").mkdir(parents=True)
    found = discover_channels()
    assert "TECH" in found
    assert "KIDS" in found


def test_oauth_ready_from_channel_token_file(tmp_path, monkeypatch):
    token = tmp_path / "youtube_token_TOPICSDIGEST.json"
    token.write_text('{"token":"file-token"}', encoding="utf-8")
    monkeypatch.delenv("YOUTUBE_ACCESS_TOKEN_JSON_TOPICSDIGEST", raising=False)
    monkeypatch.delenv("YOUTUBE_TOKEN_FILE_TOPICSDIGEST", raising=False)
    monkeypatch.setenv("CLAWUPLOAD_CHANNELS_DIR", str(tmp_path / "channels"))
    monkeypatch.setenv("CLAWUPLOAD_CHANNEL_CREDENTIALS_PATH", str(tmp_path / "channel_credentials.json"))
    monkeypatch.setattr(
        "services.control_plane.channel_discovery.channel_token_path",
        lambda channel: tmp_path / f"youtube_token_{channel}.json",
    )
    assert channel_oauth_ready("TOPICSDIGEST") is True
    assert channel_oauth_ready("TECH") is False


def test_discover_includes_channel_token_files(tmp_path, monkeypatch):
    (tmp_path / "youtube_token_TOPICSDIGEST.json").write_text("{}", encoding="utf-8")
    monkeypatch.setattr(
        "services.control_plane.channel_discovery.iter_channel_token_files",
        lambda: [tmp_path / "youtube_token_TOPICSDIGEST.json"],
    )
    monkeypatch.delenv("YOUTUBE_ACCESS_TOKEN_JSON_TOPICSDIGEST", raising=False)
    monkeypatch.setenv("CLAWUPLOAD_CHANNELS_DIR", str(tmp_path / "channels"))
    monkeypatch.setenv("CLAWUPLOAD_CHANNEL_CREDENTIALS_PATH", str(tmp_path / "channel_credentials.json"))
    found = discover_channels()
    assert "TOPICSDIGEST" in found


def test_discover_includes_channel_folders(tmp_path, monkeypatch):
    monkeypatch.setenv("CLAWUPLOAD_CHANNELS_DIR", str(tmp_path / "channels"))
    monkeypatch.setenv("CLAWUPLOAD_CHANNEL_CREDENTIALS_PATH", str(tmp_path / "channel_credentials.json"))
    (tmp_path / "channels" / "KIDS").mkdir(parents=True)
    found = discover_channels()
    assert "KIDS" in found


def test_resolve_active_channel_prefers_discovered_when_active_unset(monkeypatch):
    monkeypatch.delenv("CLAWUPLOAD_ACTIVE_CHANNEL", raising=False)
    monkeypatch.delenv("YOUTUBE_ACCESS_TOKEN_JSON_TECH", raising=False)
    monkeypatch.setenv("YOUTUBE_ACCESS_TOKEN_JSON_TOPICSDIGEST", '{"token":"x"}')

    def fake_get(key, default=None):
        values = {
            "active_configurations.active_channel_id": None,
            "active_configurations.shorts.default_channel": "TECH",
        }
        return values.get(key, default)

    monkeypatch.setattr("services.control_plane.channel_discovery.state.get", fake_get)
    monkeypatch.setattr(
        "services.control_plane.channel_discovery.discover_channels",
        lambda: ["TOPICSDIGEST"],
    )
    assert resolve_active_channel() == "TOPICSDIGEST"


def test_resolve_active_channel_keeps_explicit_selection(monkeypatch):
    monkeypatch.delenv("CLAWUPLOAD_ACTIVE_CHANNEL", raising=False)

    def fake_get(key, default=None):
        values = {
            "active_configurations.active_channel_id": "TECH",
            "active_configurations.shorts.default_channel": None,
        }
        return values.get(key, default)

    monkeypatch.setattr("services.control_plane.channel_discovery.state.get", fake_get)
    monkeypatch.setattr(
        "services.control_plane.channel_discovery.discover_channels",
        lambda: ["TOPICSDIGEST"],
    )
    assert resolve_active_channel() == "TECH"
