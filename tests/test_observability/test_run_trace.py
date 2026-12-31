"""TDD tests for structured end-to-end run tracing, redaction, API, and CLI."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient
from typer.testing import CliRunner

from cli.main import app as cli_app
from control_api.main import app as api_app


def test_run_trace_records_events_and_redacts_secrets_and_base64(tmp_path, monkeypatch):
    from services.observability.run_trace import (
        bind_run_trace,
        emit_model_io,
        emit_route_decision,
        emit_spend_gate,
        load_run_trace,
    )

    monkeypatch.setenv("CLAWUPLOAD_TRACE_DIR", str(tmp_path / "traces"))
    fake_b64 = "data:image/png;base64," + ("A" * 500)
    secret_key = "sk-or-v1-1234567890abcdef1234567890abcdef"

    with bind_run_trace("run-abc-123", pipeline="movie", channel="MAIN", universe_id="neo"):
        emit_route_decision(
            task_type="comfy_clip",
            scene_index=0,
            chosen_backend="openrouter",
            reason="hub_offline",
        )
        emit_model_io(
            provider="openrouter",
            model="bytedance/seedance-2.5-flash",
            prompt=f"Draw hero with Bearer {secret_key} and ref {fake_b64}",
            params={
                "authorization": f"Bearer {secret_key}",
                "api_key": secret_key,
                "frame_images": [{"frame_type": "first_frame", "url": fake_b64}],
                "resolution": "720p",
            },
            response_preview=f"ok token={secret_key}",
            latency_ms=420,
            tokens_in=100,
            tokens_out=20,
            estimated_usd=0.07,
            http_status=200,
            status="ok",
        )
        emit_spend_gate(
            shot_index=0,
            estimated_usd=0.07,
            spent_so_far_usd=0.14,
            cap_usd=20.0,
            decision="allow",
        )

    trace_file = tmp_path / "traces" / "movie" / "run-abc-123" / "events.jsonl"
    assert trace_file.is_file()
    raw = trace_file.read_text(encoding="utf-8")
    assert secret_key not in raw
    assert ("A" * 100) not in raw
    assert "<base64:image/png:" in raw
    assert "[REDACTED]" in raw

    rows = [json.loads(line) for line in raw.splitlines() if line.strip()]
    types = [r["event_type"] for r in rows]
    assert types[0] == "run_start"
    assert "route_decision" in types
    assert "model_io" in types
    assert "spend_gate" in types
    assert types[-1] == "run_end"

    loaded = load_run_trace("run-abc-123")
    assert loaded is not None
    assert loaded["run_id"] == "run-abc-123"
    assert loaded["pipeline"] == "movie"
    assert loaded["summary"]["openrouter_calls"] == 1
    assert loaded["summary"]["total_estimated_usd"] == 0.07


def test_run_trace_env_passthrough_works_for_shorts_and_long(tmp_path, monkeypatch):
    from services.observability.run_trace import (
        bind_run_trace,
        emit_route_decision,
        load_run_trace,
    )

    monkeypatch.setenv("CLAWUPLOAD_TRACE_DIR", str(tmp_path / "traces"))
    monkeypatch.setenv("CLAWUPLOAD_RUN_ID", "env-run-shorts-1")

    with bind_run_trace(None, pipeline="shorts", channel="DIGEST"):
        emit_route_decision(
            task_type="tts_batch",
            scene_index=1,
            chosen_backend="gtts",
            reason="hub_offline",
        )

    loaded = load_run_trace("env-run-shorts-1")
    assert loaded is not None
    assert loaded["pipeline"] == "shorts"
    assert loaded["channel"] == "DIGEST"
    assert loaded["summary"]["gtts_calls"] == 1


def test_run_trace_api_auth_and_filter(tmp_path, monkeypatch):
    from services.observability.run_trace import bind_run_trace, emit_route_decision, emit_spend_gate

    monkeypatch.setenv("CLAWUPLOAD_TRACE_DIR", str(tmp_path / "traces"))
    monkeypatch.setenv("CONTROL_API_BEARER_TOKEN", "secret-tok")

    with bind_run_trace("api-run-99", pipeline="long", channel="PHILO"):
        emit_route_decision(
            task_type="llm_batch",
            scene_index=None,
            chosen_backend="colab_hub",
            reason="hub_online",
        )
        emit_spend_gate(
            shot_index=0,
            estimated_usd=0.05,
            spent_so_far_usd=0.0,
            cap_usd=20.0,
            decision="allow",
        )

    client = TestClient(api_app)
    assert client.get("/v1/runs/api-run-99/trace").status_code == 401

    resp = client.get(
        "/v1/runs/api-run-99/trace?event_type=route_decision",
        headers={"Authorization": "Bearer secret-tok"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["run_id"] == "api-run-99"
    assert body["summary"]["colab_calls"] == 1
    assert all(e["event_type"] == "route_decision" for e in body["events"])
    assert len(body["events"]) == 1

    miss = client.get(
        "/v1/runs/does-not-exist/trace",
        headers={"Authorization": "Bearer secret-tok"},
    )
    assert miss.status_code == 404


def test_run_trace_cli_list_and_trace(tmp_path, monkeypatch):
    from services.observability.run_trace import bind_run_trace, emit_route_decision

    monkeypatch.setenv("CLAWUPLOAD_TRACE_DIR", str(tmp_path / "traces"))
    with bind_run_trace("cli-run-42", pipeline="movie", channel="MAIN", universe_id="city"):
        emit_route_decision(
            task_type="musetalk_lipsync",
            scene_index=2,
            chosen_backend="musetalk",
            reason="free_t4_live",
        )

    runner = CliRunner()
    res_list = runner.invoke(cli_app, ["runs", "list"])
    assert res_list.exit_code == 0, res_list.output
    assert "cli-run-42" in res_list.output

    res_trace = runner.invoke(cli_app, ["runs", "trace", "--run-id", "cli-run-42"])
    assert res_trace.exit_code == 0, res_trace.output
    assert "musetalk" in res_trace.output
    assert "free_t4_live" in res_trace.output
