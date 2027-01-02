from unittest.mock import patch

from fastapi.testclient import TestClient

from control_api.main import app

AUTH = {"Authorization": "Bearer test-token"}


def _client(monkeypatch):
    monkeypatch.setenv("CONTROL_API_BEARER_TOKEN", "test-token")
    return TestClient(app)


def test_setup_requires_bearer(monkeypatch):
    c = _client(monkeypatch)
    r = c.get("/v1/setup")
    assert r.status_code == 401


def test_setup_checklist_human_labels(monkeypatch):
    c = _client(monkeypatch)
    with (
        patch(
            "services.control_plane.setup_status.build_studio_status",
            return_value={
                "runtime": {"pause_all_uploads": False, "scheduler_enabled": False},
                "infra": {
                    "xtts_service_url": "http://laptop:8020",
                    "xtts_online": False,
                    "effective_voice_provider": "gtts_fallback",
                    "redis_online": False,
                },
                "activity": {},
            },
        ),
        patch("services.control_plane.setup_status.channel_oauth_ready", return_value=False),
        patch("control_api.main.apply_runtime_credentials"),
    ):
        r = c.get("/v1/setup", headers=AUTH)
    assert r.status_code == 200
    body = r.json()
    ids = [item["id"] for item in body["items"]]
    assert ids == ["unlock", "keys", "channel", "voice", "music"]
    labels = {item["id"]: item["label"] for item in body["items"]}
    assert "OpenRouter" in labels["keys"]
    assert "channel" in labels["channel"].lower()
    assert "voice" in labels["voice"].lower() or "Voice" in labels["voice"]
    assert "music" in labels["music"].lower()
    for item in body["items"]:
        assert "." not in item["label"]
        assert "voice.xtts" not in item["label"]
    assert "ready_to_produce" in body


def _studio_status():
    return {
        "runtime": {"pause_all_uploads": False, "scheduler_enabled": False},
        "infra": {
            "xtts_service_url": "http://laptop:8020",
            "xtts_online": False,
            "effective_voice_provider": "gtts_fallback",
            "redis_online": False,
        },
        "activity": {},
    }


def test_setup_keys_ready_for_discovered_channel(monkeypatch):
    c = _client(monkeypatch)
    monkeypatch.setenv("OPENROUTER_API_KEY", "or-key")
    monkeypatch.setenv("YOUTUBE_ACCESS_TOKEN_JSON_TOPICSDIGEST", '{"token":"x"}')
    monkeypatch.delenv("YOUTUBE_ACCESS_TOKEN_JSON_TECH", raising=False)
    monkeypatch.delenv("CLAWUPLOAD_ACTIVE_CHANNEL", raising=False)

    def fake_get(key, default=None):
        values = {
            "active_configurations.active_channel_id": None,
            "active_configurations.shorts.default_channel": "TECH",
            "audio.include_music": False,
            "audio.music_path": None,
        }
        return values.get(key, default)

    with (
        patch(
            "services.control_plane.setup_status.build_studio_status",
            return_value=_studio_status(),
        ),
        patch("services.control_plane.setup_status.state.get", side_effect=fake_get),
        patch("core.state.state.get", side_effect=fake_get),
        patch("services.control_plane.channel_discovery.state.get", side_effect=fake_get),
        patch(
            "services.control_plane.channel_discovery.discover_channels",
            return_value=["TOPICSDIGEST"],
        ),
        patch("control_api.main.apply_runtime_credentials"),
    ):
        r = c.get("/v1/setup", headers=AUTH)
    assert r.status_code == 200
    body = r.json()
    keys = next(item for item in body["items"] if item["id"] == "keys")
    channel = next(item for item in body["items"] if item["id"] == "channel")
    assert body["active_channel"] == "TOPICSDIGEST"
    assert channel["ok"] is True
    assert keys["ok"] is True


def test_setup_music_resolves_relative_path_under_music_root(tmp_path, monkeypatch):
    import utils.audio_options as audio_options

    c = _client(monkeypatch)
    track = tmp_path / "philosophy" / "bed.mp3"
    track.parent.mkdir()
    track.write_bytes(b"ID3")
    monkeypatch.setattr(audio_options, "MUSIC_BASE_DIR", str(tmp_path))
    monkeypatch.setenv("CLAWUPLOAD_INCLUDE_MUSIC", "true")
    monkeypatch.setenv("CLAWUPLOAD_INCLUDE_MUSIC_PATH", "philosophy/bed.mp3")

    def fake_get(key, default=None):
        values = {
            "active_configurations.active_channel_id": "TOPICSDIGEST",
            "active_configurations.shorts.default_channel": "TECH",
            "audio.include_music": True,
            "audio.music_path": None,
        }
        return values.get(key, default)

    with (
        patch(
            "services.control_plane.setup_status.build_studio_status",
            return_value=_studio_status(),
        ),
        patch("services.control_plane.setup_status.state.get", side_effect=fake_get),
        patch("services.control_plane.setup_status.channel_oauth_ready", return_value=True),
        patch("control_api.main.apply_runtime_credentials"),
    ):
        r = c.get("/v1/setup", headers=AUTH)
    assert r.status_code == 200
    music = next(item for item in r.json()["items"] if item["id"] == "music")
    assert music["ok"] is True
    assert "bed.mp3" in music["hint"]


def test_config_fields_have_human_labels(monkeypatch):
    c = _client(monkeypatch)
    r = c.get("/v1/config/fields", headers=AUTH)
    assert r.status_code == 200
    fields = r.json()["fields"]
    assert fields
    keys = {f["key"] for f in fields}
    assert "voice.xtts_service_url" not in keys
    assert "compute_hub.tts_engine" not in keys
    assert "voice.provider" in keys
    assert "voice.openrouter_fallback_enabled" in keys
    assert "voice.openrouter_tts_model" in keys
    assert "voice.openrouter_voice" in keys
    assert "audio.music_path" in keys
    for field in fields:
        assert field["label"]
        assert field["label"] != field["key"]
        assert field["kind"] in {"bool", "number", "text", "path", "url", "select"}
        if field["kind"] in {"path", "url"}:
            assert field["key"] in {
                "voice.speaker_wav",
                "audio.music_path",
                "active_configurations.shorts.default_topics_file",
                "cinema.comfyui_base_url",
                "infrastructure.redis_url",
                "infrastructure.celery_broker_url",
                "compute_hub.hub_dir",
            }
