"""TDD tests for the public root landing page served at GET /."""

from __future__ import annotations

from fastapi.testclient import TestClient

from control_api import main as api_main


def test_root_serves_landing_html_without_auth_and_keeps_app_spa(tmp_path, monkeypatch):
    dist = tmp_path / "dist"
    dist.mkdir(parents=True, exist_ok=True)
    (dist / "landing.html").write_text("<!doctype html><html><title>ClawUpload Landing</title><body>Studio</body></html>", encoding="utf-8")
    (dist / "index.html").write_text("<!doctype html><html><title>ClawUpload Studio PWA</title><body><div id='root'></div></body></html>", encoding="utf-8")
    monkeypatch.setattr(api_main, "_CLIENT_DIST", dist)
    monkeypatch.setenv("CONTROL_API_BEARER_TOKEN", "super-secret-bearer-value")

    c = TestClient(api_main.app)

    r_root = c.get("/")
    assert r_root.status_code == 200
    assert "ClawUpload Landing" in r_root.text
    assert "super-secret-bearer-value" not in r_root.text
    assert "no-cache" in r_root.headers.get("cache-control", "")

    r_app = c.get("/app/")
    assert r_app.status_code == 200
    assert "ClawUpload Studio PWA" in r_app.text

    r_health = c.get("/v1/health")
    assert r_health.status_code == 200
    assert r_health.json() == {"status": "ok"}


def test_root_falls_back_to_index_html_when_landing_missing(tmp_path, monkeypatch):
    dist = tmp_path / "dist"
    dist.mkdir(parents=True, exist_ok=True)
    (dist / "index.html").write_text("<!doctype html><html><title>Fallback PWA</title></html>", encoding="utf-8")
    monkeypatch.setattr(api_main, "_CLIENT_DIST", dist)

    c = TestClient(api_main.app)
    r_root = c.get("/")
    assert r_root.status_code == 200
    assert "Fallback PWA" in r_root.text
