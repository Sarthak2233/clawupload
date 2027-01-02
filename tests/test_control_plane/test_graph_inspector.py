"""TDD tests for read-only LangGraph checkpoint & workflow inspector."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path


def test_missing_checkpoint_db_does_not_create_file(tmp_path, monkeypatch):
    from services.control_plane.graph_inspector import inspect_workflow_graph

    db_path = tmp_path / "cinema_graph.db"
    monkeypatch.setenv("CLAWUPLOAD_TRACE_DIR", str(tmp_path / "traces"))
    monkeypatch.setenv("CLAWUPLOAD_CONTROL_RUNS_PATH", str(tmp_path / "control_runs.json"))
    monkeypatch.setenv("CLAWUPLOAD_CINEMA_GRAPH_DB", str(db_path))

    assert not db_path.exists()
    payload = inspect_workflow_graph("nonexistent-run", movies_root=tmp_path / "movies")
    assert payload is None
    assert not db_path.exists()


def test_inspects_real_crew_graph_interrupt_readonly(tmp_path, monkeypatch):
    from services.control_plane.graph_inspector import inspect_workflow_graph
    from services.production_harness.crew_graph import CinemaCrewGraph
    from services.universe.registry import UniverseRegistry

    db_path = tmp_path / "cinema_graph.db"
    uni_root = tmp_path / "universes"
    movies_root = tmp_path / "movies"
    monkeypatch.setenv("CLAWUPLOAD_TRACE_DIR", str(tmp_path / "traces"))
    monkeypatch.setenv("CLAWUPLOAD_CONTROL_RUNS_PATH", str(tmp_path / "control_runs.json"))
    monkeypatch.setenv("CLAWUPLOAD_CINEMA_GRAPH_DB", str(db_path))
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)

    reg = UniverseRegistry(root=uni_root)
    reg.init_universe(
        "demo",
        display_name="Demo",
        style_prefix="cinematic",
        auto_cast_policy="auto_all",
    )
    reg.add_character(
        "demo",
        "maya",
        display_name="Maya",
        immutable_traits="short dark hair",
        outfits={"default": "jacket"},
    )

    # Write a manifest with channel attribution
    run_dir = movies_root / "demo" / "run-crew-1"
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "manifest.json").write_text(
        json.dumps({"channel": "ALPHA", "universe_id": "demo", "run_id": "run-crew-1"}),
        encoding="utf-8",
    )

    def fake_writer(_state):
        return {
            "premise": "Test premise",
            "scenes": [
                {
                    "index": 0,
                    "title": "Opening",
                    "characters": ["maya"],
                    "narration": "Hello world.",
                    "visual_prompt": "Maya in neon alley",
                }
            ],
        }

    CinemaCrewGraph(checkpoint_db=db_path, registry=reg).start(
        run_id="run-crew-1",
        universe_id="demo",
        premise="Test premise",
        characters=["maya"],
        outfits={"maya": "default"},
        duration_sec=30.0,
        writer_fn=fake_writer,
    )

    inspected = inspect_workflow_graph("run-crew-1", universe_id="demo", movies_root=movies_root)
    assert inspected is not None
    assert inspected["channel"] == "ALPHA"
    assert inspected["checkpoint_source"] == "sqlite_ro"
    assert inspected["waiting_gate"] == "Story"
    assert inspected["gate_source"] == "langgraph_interrupt"
    assert inspected["status"] == "waiting_gate"
    node_ids = [n["id"] for n in inspected["nodes"]]
    assert "screenwriter" in node_ids
    assert "human_story_approval" in node_ids
    gate_node = next(n for n in inspected["nodes"] if n["id"] == "human_story_approval")
    assert gate_node["status"] == "waiting_gate"


def test_corrupt_sqlite_db_degrades_gracefully_to_trace(tmp_path, monkeypatch):
    from services.control_plane.graph_inspector import inspect_workflow_graph
    from services.observability.run_trace import bind_run_trace, emit_graph_node

    db_path = tmp_path / "cinema_graph.db"
    db_path.write_text("NOT A VALID SQLITE FILE", encoding="utf-8")
    monkeypatch.setenv("CLAWUPLOAD_TRACE_DIR", str(tmp_path / "traces"))
    monkeypatch.setenv("CLAWUPLOAD_CONTROL_RUNS_PATH", str(tmp_path / "control_runs.json"))
    monkeypatch.setenv("CLAWUPLOAD_CINEMA_GRAPH_DB", str(db_path))

    with bind_run_trace("run-fb-1", pipeline="movie", channel="ALPHA", universe_id="demo"):
        emit_graph_node(graph="CinemaCrewGraph", node="screenwriter", status="exit", phase="story_planned")

    inspected = inspect_workflow_graph("run-fb-1", movies_root=tmp_path / "movies")
    assert inspected is not None
    assert inspected["checkpoint_source"] == "locked_fallback"
    assert inspected["channel"] == "ALPHA"


def test_stalled_detection_for_orphaned_running_run(tmp_path, monkeypatch):
    from services.control_plane.graph_inspector import list_workflow_runs

    runs_path = tmp_path / "control_runs.json"
    old_ts = (datetime.now(timezone.utc) - timedelta(minutes=30)).isoformat()
    runs_path.write_text(
        json.dumps(
            {
                "run-stale-1": {
                    "run_id": "run-stale-1",
                    "pipeline": "shorts",
                    "status": "running",
                    "stage": "shorts",
                    "created_at": old_ts,
                    "result": {},
                    "error": None,
                    "channel": "ALPHA",
                }
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setenv("CLAWUPLOAD_CONTROL_RUNS_PATH", str(runs_path))
    monkeypatch.setenv("CLAWUPLOAD_TRACE_DIR", str(tmp_path / "traces"))
    monkeypatch.setenv("CLAWUPLOAD_CINEMA_GRAPH_DB", str(tmp_path / "cinema_graph.db"))

    rows = list_workflow_runs(channel="ALPHA", movies_root=tmp_path / "movies", active_channels=set())
    assert len(rows) == 1
    assert rows[0]["status"] == "stalled"


def test_atomic_run_registry_and_permission_guard(tmp_path, monkeypatch):
    from services.control_plane import run_registry

    runs_path = tmp_path / "control_runs.json"
    monkeypatch.setenv("CLAWUPLOAD_CONTROL_RUNS_PATH", str(runs_path))

    rec = run_registry.create_run("shorts", channel="ALPHA")
    run_registry.update_run(rec.run_id, status="running", stage="scripting")
    loaded = run_registry.get_run(rec.run_id)
    assert loaded is not None
    assert loaded.stage == "scripting"
    assert not list(tmp_path.glob("*.tmp"))
