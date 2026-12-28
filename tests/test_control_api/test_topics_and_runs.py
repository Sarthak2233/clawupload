from unittest.mock import patch

from fastapi.testclient import TestClient

from control_api.main import app


def _client(monkeypatch):
    monkeypatch.setenv("CONTROL_API_BEARER_TOKEN", "test-token")
    return TestClient(app)


AUTH = {"Authorization": "Bearer test-token"}


def test_topics_list_uses_topic_store(tmp_path, monkeypatch):
    from services.content import topic_store as ts

    monkeypatch.setattr(ts, "TOPICS_DIR", tmp_path)
    (tmp_path / "shorts_TECH.txt").write_text("# comment\nAlpha | images=2\nBeta\n", encoding="utf-8")
    out = tmp_path / "out"
    out.mkdir()
    monkeypatch.setattr(ts, "_default_output_dir", lambda: str(out))
    c = _client(monkeypatch)
    r = c.get("/v1/topics?channel=TECH", headers=AUTH)
    assert r.status_code == 200
    body = r.json()
    texts = [p["topic_text"] if isinstance(p, dict) else p for p in body["pending"]]
    assert "Alpha" in texts
    assert "Beta" in texts
    assert body["processed"] == []


def test_topics_crud(tmp_path, monkeypatch):
    from services.content import topic_store as ts

    monkeypatch.setattr(ts, "TOPICS_DIR", tmp_path)
    (tmp_path / "shorts_TECH.txt").write_text("Keep\n", encoding="utf-8")
    c = _client(monkeypatch)
    r = c.post("/v1/topics", headers=AUTH, json={"channel": "TECH", "topic_text": "New one"})
    assert r.status_code == 200
    listed = c.get("/v1/topics?channel=TECH", headers=AUTH).json()
    hashes = {p["topic_hash"]: p["topic_text"] for p in listed["pending"]}
    new_hash = [h for h, t in hashes.items() if t == "New one"][0]
    r2 = c.patch(f"/v1/topics/{new_hash}", headers=AUTH, json={"channel": "TECH", "topic_text": "Renamed"})
    assert r2.status_code == 200
    listed2 = c.get("/v1/topics?channel=TECH", headers=AUTH).json()
    renamed_hash = [p["topic_hash"] for p in listed2["pending"] if p["topic_text"] == "Renamed"][0]
    r3 = c.delete(f"/v1/topics/{renamed_hash}?channel=TECH", headers=AUTH)
    assert r3.status_code == 200


def test_shorts_run_requires_oauth(monkeypatch):
    monkeypatch.delenv("YOUTUBE_ACCESS_TOKEN_JSON_TECH", raising=False)
    monkeypatch.delenv("YOUTUBE_ACCESS_TOKEN_JSON", raising=False)
    c = _client(monkeypatch)
    with patch("control_api.main.channel_oauth_ready", return_value=False):
        r = c.post("/v1/runs", headers=AUTH, json={"channel": "TECH", "from_file": True})
    assert r.status_code == 422


def test_shorts_run_sets_active_channel(monkeypatch):
    import json

    c = _client(monkeypatch)
    captured = {}

    class FakeProc:
        def poll(self):
            return 0

    def fake_popen(cmd, env=None, cwd=None, **kwargs):
        captured["cmd"] = cmd
        captured["env"] = env or {}
        return FakeProc()

    with (
        patch("control_api.main.channel_oauth_ready", return_value=True),
        patch("control_api.main.subprocess.Popen", side_effect=fake_popen),
        patch("services.storage.channel_credentials.migrate_channel_folder"),
    ):
        r = c.post("/v1/runs", headers=AUTH, json={"channel": "tech", "topic": "Hello"})
        assert r.status_code == 200

    assert captured["env"].get("CLAWUPLOAD_ACTIVE_CHANNEL") == "TECH"
    assert captured["env"].get("CLAWUPLOAD_CHANNEL_SCOPE") == "TECH"
    assert "control_api.run_worker" in captured["cmd"]
    payload = json.loads(captured["cmd"][captured["cmd"].index("--payload") + 1])
    assert payload["channel"] == "TECH"
    assert payload["topic"] == "Hello"
