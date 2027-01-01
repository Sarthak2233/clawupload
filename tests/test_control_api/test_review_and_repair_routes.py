"""TDD tests for Control API review, edit-notes, repair-approval, and RunPod enqueue routes."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from control_api.main import app


def test_review_edit_notes_and_runpod_enqueue_routes(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("CONTROL_API_BEARER_TOKEN", "test-tok")
    headers = {"Authorization": "Bearer test-tok"}
    run_dir = tmp_path / "movies" / "noir" / "run-1"
    run_dir.mkdir(parents=True)
    (run_dir / "beat_sheet.json").write_text(json.dumps({"scenes": [{"index": 0, "narration": "Test."}]}), encoding="utf-8")
    (run_dir / "shot_list.json").write_text(json.dumps({"scenes": [{"index": 0, "media": "video"}]}), encoding="utf-8")
    (run_dir / "edit_notes_v1.json").write_text(
        json.dumps(
            {
                "pass_index": 1,
                "verdict": "needs_reedit",
                "dirty_shots": [0],
                "cpu_notes": [],
                "gpu_notes": [{"shot_index": 0, "action": "comfy_inpaint", "layer": "gpu_comfy"}],
            }
        ),
        encoding="utf-8",
    )
    (run_dir / "manifest.json").write_text(
        json.dumps({"cost_gate": {"provider": "runpod", "estimated_usd": 1.2, "cap_usd": 5.0, "within_cap": True}}),
        encoding="utf-8",
    )

    client = TestClient(app)
    with patch("control_api.main._movie_run_dir", return_value=run_dir):
        unauth = client.get("/v1/movie/runs/noir/run-1/edit-notes")
        assert unauth.status_code == 401

        r_notes = client.get("/v1/movie/runs/noir/run-1/edit-notes", headers=headers)
        assert r_notes.status_code == 200
        body = r_notes.json()
        assert body["edit_notes"]["dirty_shots"] == [0]
        assert body["cost_gate"]["provider"] == "runpod"

        with patch("services.runpod.producer_bridge.build_mailbox") as mock_mb:
            from services.runpod.r2_mailbox import LocalMailbox

            mb = LocalMailbox(tmp_path / "mb")
            mock_mb.return_value = mb
            r_enq = client.post(
                "/v1/runpod/enqueue",
                headers=headers,
                json={"universe": "noir", "run_id": "run-1", "dirty_only": True},
            )
            assert r_enq.status_code == 200
            assert r_enq.json()["enqueued"] == 1
