from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from control_api.main import app


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("CONTROL_API_BEARER_TOKEN", "test-token")
    return TestClient(app)


def test_health_no_auth():
    c = TestClient(app)
    r = c.get("/v1/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_status_requires_bearer(client):
    r = client.get("/v1/status")
    assert r.status_code == 401


def test_status_with_bearer(client):
    with patch(
        "services.control_plane.studio_status.build_studio_status",
        return_value={"runtime": {}, "infra": {}, "activity": {}},
    ):
        r = client.get("/v1/status", headers={"Authorization": "Bearer test-token"})
    assert r.status_code == 200
    assert "runtime" in r.json()


def test_capabilities_payload(client):
    with patch(
        "services.production_harness.capability_resolver.CapabilityResolver.to_api_payload",
        return_value={"visual_continuity": {"requested_mode": "lite"}, "voice": {}},
    ):
        r = client.get(
            "/v1/studio/capabilities",
            headers={"Authorization": "Bearer test-token"},
        )
    assert r.status_code == 200
    assert r.json()["visual_continuity"]["requested_mode"] == "lite"


def test_approve_movie_stage(client, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    run_dir = tmp_path / "output" / "movies" / "u1" / "run1"
    run_dir.mkdir(parents=True)
    (run_dir / "approvals.json").write_text(
        '{"Story":{"status":"pending","by":null,"at":null,"note":""}}',
        encoding="utf-8",
    )
    r = client.post(
        "/v1/movie/runs/u1/run1/approve",
        headers={"Authorization": "Bearer test-token"},
        json={"stage": "Story", "note": "ok", "rejected": False},
    )
    assert r.status_code == 200
    assert r.json()["approvals"]["Story"]["status"] == "approved"