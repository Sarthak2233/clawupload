"""TDD tests for Control API RunPod batch & per-channel credential routes."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from control_api.main import app

AUTH = {"Authorization": "Bearer test-token"}


def _client(monkeypatch):
    monkeypatch.setenv("CONTROL_API_BEARER_TOKEN", "test-token")
    return TestClient(app)


def test_runpod_routes_require_bearer_auth(monkeypatch):
    c = _client(monkeypatch)
    assert c.get("/v1/runpod/status").status_code == 401
    assert c.get("/v1/runpod/plan").status_code == 401
    assert c.post("/v1/runpod/launch", json={}).status_code == 401
    assert c.post("/v1/runpod/stop").status_code == 401


def test_runpod_launch_blocks_when_over_cap(monkeypatch):
    c = _client(monkeypatch)
    fake_wd = MagicMock()
    fake_wd.launch_batch_session.side_effect = ValueError("Projected $12.00 exceeds max_session_usd $5.00")
    with patch("services.runpod.watchdog.build_default_watchdog", return_value=fake_wd):
        r = c.post("/v1/runpod/launch", json={"gpu_key": "h100_80gb", "max_session_usd": 5.0}, headers=AUTH)
    assert r.status_code == 400
    assert "max_session_usd" in r.json()["detail"]


def test_runpod_stop_and_channel_credential_routes(monkeypatch, tmp_path):
    monkeypatch.setenv("CLAWUPLOAD_CHANNELS_DIR", str(tmp_path / "channels"))
    monkeypatch.setenv("CLAWUPLOAD_CHANNEL_CREDENTIALS_PATH", str(tmp_path / "creds.json"))
    monkeypatch.setenv("CLAWUPLOAD_TOPICS_DIR", str(tmp_path / "topics"))
    c = _client(monkeypatch)

    c.post("/v1/channels", json={"channel": "ALPHA"}, headers=AUTH)
    r_rp = c.put("/v1/channels/ALPHA/runpod", json={"api_key": "rp_secret_1"}, headers=AUTH)
    assert r_rp.status_code == 200
    assert r_rp.json()["runpod_present"] is True
    assert r_rp.json()["runpod_source"] == "channel"
    assert "rp_secret_1" not in r_rp.text

    r_r2 = c.put(
        "/v1/channels/ALPHA/r2",
        json={
            "endpoint": "https://acct.r2.cloudflarestorage.com",
            "bucket": "alpha-transit",
            "access_key_id": "ak_1",
            "secret_access_key": "sk_secret_1",
        },
        headers=AUTH,
    )
    assert r_r2.status_code == 200
    assert r_r2.json()["r2_configured"] is True
    assert r_r2.json()["r2_bucket"] == "alpha-transit"
    assert "sk_secret_1" not in r_r2.text

    assert c.delete("/v1/channels/ALPHA/runpod", headers=AUTH).status_code == 200
    assert c.delete("/v1/channels/ALPHA/r2", headers=AUTH).status_code == 200

    fake_wd = MagicMock()
    fake_wd.emergency_stop_all.return_value = ["pod_x"]
    with patch("services.runpod.watchdog.build_default_watchdog", return_value=fake_wd):
        r_stop = c.post("/v1/runpod/stop", headers=AUTH)
    assert r_stop.status_code == 200
    assert r_stop.json()["terminated"] == ["pod_x"]
