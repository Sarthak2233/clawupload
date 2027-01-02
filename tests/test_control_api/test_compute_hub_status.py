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


def test_studio_status_reports_unified_voice_when_colab_offline(tmp_path, monkeypatch):
    monkeypatch.setenv("COLAB_HUB_SKIP_LOCAL_AI", "1")
    monkeypatch.setenv("COLAB_HUB_DIR", str(tmp_path))
    monkeypatch.setenv("CLAWUPLOAD_VOICE_PROVIDER", "colab_hub:qwen3_tts")
    monkeypatch.setenv("CLAWUPLOAD_OPENROUTER_TTS_FALLBACK", "0")
    from services.control_plane.studio_status import build_studio_status

    s = build_studio_status()
    assert "xtts_online" not in s["infra"]
    assert s["infra"]["effective_voice_provider"] == "gtts"
    assert s["infra"]["voice"]["selected"] == "colab_hub:qwen3_tts"
    assert s["infra"]["colab_hub"]["online"] is False


def test_studio_status_reports_colab_hub_tts_when_online_and_capable(tmp_path, monkeypatch):
    monkeypatch.setenv("COLAB_HUB_DIR", str(tmp_path))
    monkeypatch.setenv("COLAB_HUB_SKIP_LOCAL_AI", "1")
    monkeypatch.setenv("CLAWUPLOAD_VOICE_PROVIDER", "colab_hub:qwen3_tts")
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
    assert s["infra"]["effective_voice_provider"] == "colab_hub:qwen3_tts"


def test_voice_models_endpoint_lists_colab_openrouter_and_gtts(tmp_path, monkeypatch):
    monkeypatch.setenv("CONTROL_API_BEARER_TOKEN", "test-token")
    monkeypatch.setenv("COLAB_HUB_DIR", str(tmp_path))
    monkeypatch.setenv("CLAWUPLOAD_VOICE_PROVIDER", "openrouter:custom/my-voice-v1")
    c = _client(monkeypatch)
    with patch("utils.openrouter_pricing.get_tts_catalog", return_value=([{"slug": "inworld/tts-2-flash", "name": "Inworld TTS-2 Flash", "pricing_label": "$15 / 1M chars", "voices": ["Ashley"], "supported_formats": ["mp3"], "source": "live"}], "live")):
        r = c.get("/v1/voice/models", headers=AUTH)
    assert r.status_code == 200
    body = r.json()
    ids = {m["id"] for m in body["models"]}
    assert "colab_hub:qwen3_tts" in ids
    assert "openrouter:inworld/tts-2-flash" in ids
    assert "openrouter:custom/my-voice-v1" in ids  # saved custom model preserved
    assert "gtts" in ids
    or_entry = next(m for m in body["models"] if m["id"] == "openrouter:inworld/tts-2-flash")
    assert or_entry["badge"] == "OpenRouter"
