"""TDD tests for graph_node trace events, runpod_calls summary, and channel filtering."""

from __future__ import annotations

import json


def test_emit_graph_node_and_runpod_calls_summary(tmp_path, monkeypatch):
    from services.observability.run_trace import (
        bind_run_trace,
        emit_graph_node,
        emit_route_decision,
        list_run_traces,
        load_run_trace,
    )

    monkeypatch.setenv("CLAWUPLOAD_TRACE_DIR", str(tmp_path / "traces"))
    secret = "sk-or-v1-abcdef1234567890abcdef1234567890"

    with bind_run_trace("run-rp-1", pipeline="movie", channel="ALPHA", universe_id="neo"):
        emit_graph_node(
            graph="CinemaCrewGraph",
            node="screenwriter",
            status="enter",
            phase="intake",
            thread_id="run-rp-1",
            detail={"api_key": secret},
        )
        emit_route_decision(
            task_type="comfy_clip",
            scene_index=0,
            chosen_backend="runpod",
            reason="preset_budget_batch_runpod",
        )
        emit_graph_node(
            graph="CinemaCrewGraph",
            node="screenwriter",
            status="exit",
            phase="story_planned",
            thread_id="run-rp-1",
        )

    with bind_run_trace("run-beta-1", pipeline="shorts", channel="BETA"):
        emit_route_decision(
            task_type="tts_batch",
            scene_index=0,
            chosen_backend="runpod",
            reason="preset",
        )

    trace_path = tmp_path / "traces" / "movie" / "run-rp-1" / "events.jsonl"
    raw = trace_path.read_text(encoding="utf-8")
    assert secret not in raw
    assert "[REDACTED]" in raw

    rows = [json.loads(line) for line in raw.splitlines() if line.strip()]
    node_rows = [r for r in rows if r["event_type"] == "graph_node"]
    assert len(node_rows) == 2
    assert node_rows[0]["graph"] == "CinemaCrewGraph"
    assert node_rows[0]["node"] == "screenwriter"
    assert node_rows[0]["status"] == "enter"
    assert node_rows[1]["status"] == "exit"

    loaded = load_run_trace("run-rp-1")
    assert loaded is not None
    assert loaded["summary"]["runpod_calls"] == 1
    assert loaded["summary"]["graph_nodes_seen"] == 1

    alpha_only = list_run_traces(channel="ALPHA")
    assert [r["run_id"] for r in alpha_only] == ["run-rp-1"]
    all_runs = list_run_traces()
    assert len(all_runs) == 2
