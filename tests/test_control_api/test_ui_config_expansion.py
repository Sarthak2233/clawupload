import json
from unittest.mock import patch

from fastapi.testclient import TestClient

from control_api.main import app
from core.state import StudioState

AUTH = {"Authorization": "Bearer test-token"}


def _client(monkeypatch):
    monkeypatch.setenv("CONTROL_API_BEARER_TOKEN", "test-token")
    return TestClient(app)


def test_omni_secrets_routes_removed(monkeypatch):
    c = _client(monkeypatch)
    assert c.get("/v1/secrets/profiles", headers=AUTH).status_code == 404
    assert c.post("/v1/secrets/profiles", headers=AUTH, json={}).status_code == 404


def test_scheduler_per_channel_and_global_endpoints(tmp_path, monkeypatch):
    st = StudioState(state_path=tmp_path / "studio_state.json")
    monkeypatch.setenv("CLAWUPLOAD_SCHEDULER_HEARTBEAT_PATH", str(tmp_path / "hb.json"))
    c = _client(monkeypatch)

    with (
        patch("core.state.state", st),
        patch("control_api.main.discover_channels", return_value=["ALPHA", "BETA"]),
        patch("services.content.topic_store.list_topics_audit", return_value={"exhausted": False}),
    ):
        r = c.put(
            "/v1/scheduler",
            headers=AUTH,
            json={
                "channel": "alpha",
                "enabled": True,
                "mode": "interval",
                "interval_minutes": 120,
                "active_window": {"enabled": True, "start": "09:00", "end": "18:00", "days": ["mon", "wed"], "timezone": "UTC"},
                "keep_alive": {"mode": "manual"},
                "max_runs_per_day": 3,
            },
        )
        assert r.status_code == 200
        data = r.json()
        assert data["enabled"] is False  # global kill-switch still off!
        assert data["channel"] == "ALPHA"
        assert data["profile"]["interval_minutes"] == 120
        assert data["status_label"] == "Global off"

        beta = c.get("/v1/scheduler?channel=BETA", headers=AUTH).json()
        assert beta["profile"]["enabled"] is False
        assert beta["profile"]["interval_minutes"] == 360

        bad = c.put("/v1/scheduler", headers=AUTH, json={"channel": "ALPHA", "enabled": True, "interval_minutes": 5})
        assert bad.status_code == 400

        glob = c.put("/v1/scheduler/global", headers=AUTH, json={"enabled": True})
        assert glob.status_code == 200
        assert glob.json()["enabled"] is True


def test_concurrent_runs_different_channels_allowed_same_blocked(monkeypatch):
    import control_api.main as cm

    c = _client(monkeypatch)
    cm._ACTIVE_CHANNEL_PROCS.clear()

    class RunningProc:
        def poll(self):
            return None

    with (
        patch("control_api.main.channel_oauth_ready", return_value=True),
        patch("control_api.main.subprocess.Popen", return_value=RunningProc()),
        patch("services.storage.channel_credentials.migrate_channel_folder"),
    ):
        r1 = c.post("/v1/runs", headers=AUTH, json={"channel": "ALPHA", "topic": "One"})
        r2 = c.post("/v1/runs", headers=AUTH, json={"channel": "BETA", "topic": "Two"})
        r3 = c.post("/v1/runs", headers=AUTH, json={"channel": "ALPHA", "topic": "Dup"})

    cm._ACTIVE_CHANNEL_PROCS.clear()
    assert r1.status_code == 200
    assert r2.status_code == 200
    assert r3.status_code == 409


def test_config_channel_scoping_and_reset(tmp_path, monkeypatch):
    st = StudioState(state_path=tmp_path / "studio_state.json")
    c = _client(monkeypatch)
    with patch("core.state.state", st):
        p1 = c.patch("/v1/config", headers=AUTH, json={"channel": "ALPHA", "values": {"voice.base_speed": 1.2}})
        assert p1.status_code == 200
        assert p1.json()["voice.base_speed"] == 1.2

        g_beta = c.get("/v1/config?channel=BETA", headers=AUTH)
        assert g_beta.json()["voice.base_speed"] == 1.0

        res = c.post("/v1/config/reset", headers=AUTH)
        assert res.status_code == 200
        assert c.get("/v1/config?channel=ALPHA", headers=AUTH).json()["voice.base_speed"] == 1.0


def test_catalog_music_and_playlist_update(tmp_path, monkeypatch):
    music_dir = tmp_path / "music" / "calm"
    music_dir.mkdir(parents=True)
    (music_dir / "track.mp3").write_bytes(b"ID3")
    monkeypatch.setattr("core.constants.MUSIC_BASE_DIR", str(tmp_path / "music"))

    c = _client(monkeypatch)
    m = c.get("/v1/catalog/music", headers=AUTH)
    assert m.status_code == 200
    assert "calm/track.mp3" in m.json()["tracks"]

    with patch("core.config.update_playlist_profile", return_value={"channel": "ALPHA", "youtube_playlist": "Updated"}) as mock_upd:
        p = c.put("/v1/catalog/playlists/shorts/ALPHA", headers=AUTH, json={"updates": {"youtube_playlist": "Updated"}})
        assert p.status_code == 200
        assert p.json()["playlist"]["youtube_playlist"] == "Updated"
        mock_upd.assert_called_once_with("shorts", "ALPHA", {"youtube_playlist": "Updated"})


def test_maintenance_cleanup_and_create_series(tmp_path, monkeypatch):
    from services.universe.registry import UniverseRegistry

    reg = UniverseRegistry(root=tmp_path / "universes")
    reg.init_universe("demo", display_name="Demo")

    c = _client(monkeypatch)
    with patch("utils.run_cleanup.clear_pipeline_temps", return_value=7):
        cl = c.post("/v1/maintenance/cleanup", headers=AUTH)
        assert cl.status_code == 200
        assert cl.json() == {"removed": 7}

    with patch("services.universe.registry.UniverseRegistry", return_value=reg):
        sr = c.post(
            "/v1/cinema/universes/demo/series",
            headers=AUTH,
            json={"id": "arc1", "display_name": "Arc One", "description": "darker"},
        )
        assert sr.status_code == 200
        assert sr.json() == {"universe_id": "demo", "series_id": "arc1"}
        loaded = reg.load_series("demo", "arc1")
        assert loaded.tone_shift == "darker"


def test_channel_env_routes(tmp_path, monkeypatch):
    monkeypatch.setenv("CLAWUPLOAD_CHANNEL_CREDENTIALS_PATH", str(tmp_path / "creds.json"))
    monkeypatch.setenv("CLAWUPLOAD_CHANNELS_DIR", str(tmp_path / "channels"))
    monkeypatch.setenv("CLAWUPLOAD_YOUTUBE_TOKEN_DIR", str(tmp_path))
    c = _client(monkeypatch)
    r = c.put("/v1/channels/ALPHA/env", headers=AUTH, json={"values": {"EXTRA_KEY": "abc"}})
    assert r.status_code == 200
    assert "EXTRA_KEY" in r.json()["env_keys"]
    assert "abc" not in json.dumps(r.json())

    r2 = c.delete("/v1/channels/ALPHA/env/EXTRA_KEY", headers=AUTH)
    assert r2.status_code == 200
    assert r2.json()["env_keys"] == []
