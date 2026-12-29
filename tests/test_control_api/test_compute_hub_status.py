import json
from datetime import datetime, timezone
from unittest.mock import patch

from fastapi.testclient import TestClient

from control_api.main import app

AUTH = {"Authorization": "Bearer test-token"}


def _client(monkeypatch):
    monkeypatch.setenv("CONTROL_API_BEARER_TOKEN", "test-token")
    return TestClient(app)


def test_compute_hub_status_requires_auth(monkeypatch):
    c = _client(monkeypatch)
    assert c.get("/v1/compute-hub/status").status_code == 401


def test_compute_hub_status_returns_summary(tmp_path, monkeypatch):
    monkeypatch.setenv("COLAB_HUB_DIR", str(tmp_path))
    monkeypatch.setenv("COLAB_HUB_ENABLED", "1")
    monkeypatch.setenv("COLAB_HUB_FAILOVER_TO_OPENROUTER", "1")
    c = _client(monkeypatch)
    r = c.get("/v1/compute-hub/status", headers=AUTH)
    assert r.status_code == 200
    body = r.json()
    assert body["online"] is False
    assert body["failover_to_openrouter"] is True
    assert body["writable"] is True
    assert body["stop_requested"] is False
    assert "budget_mode" in body
    assert "routes" in body
    assert body["counts"]["pending"] == 0


def test_studio_status_skips_local_xtts_probe_when_skip_local_ai(tmp_path, monkeypatch):
    monkeypatch.setenv("COLAB_HUB_SKIP_LOCAL_AI", "1")
    monkeypatch.setenv("COLAB_HUB_DIR", str(tmp_path))
    monkeypatch.setenv("COLAB_HUB_TTS_ENGINE", "qwen3_tts")
    from services.control_plane.studio_status import build_studio_status

    with patch("services.control_plane.studio_status._check_xtts_service") as mock_xtts:
        s = build_studio_status()
    mock_xtts.assert_not_called()
    assert s["infra"]["xtts_online"] is False
    assert s["infra"]["effective_voice_provider"] == "gtts_fallback"
    assert s["infra"]["colab_hub"]["online"] is False


def test_studio_status_reports_colab_hub_tts_when_online_and_capable(tmp_path, monkeypatch):
    monkeypatch.setenv("COLAB_HUB_DIR", str(tmp_path))
    monkeypatch.setenv("COLAB_HUB_SKIP_LOCAL_AI", "1")
    monkeypatch.setenv("COLAB_HUB_TTS_ENGINE", "qwen3_tts")
    (tmp_path / "heartbeat.json").write_text(
        json.dumps(
            {
                "updated_at": datetime.now(timezone.utc).isoformat(),
                "state": "idle",
                "gpu": "Tesla T4",
                "profile": "free_t4",
                "accelerator": "cuda",
                "capabilities": ["hello_gpu", "tts_batch", "llm_batch"],
            }
        ),
        encoding="utf-8",
    )
    from services.control_plane.studio_status import build_studio_status

    s = build_studio_status()
    assert s["infra"]["effective_voice_provider"] == "colab_hub_qwen3_tts"
