"""TDD tests for Control API workflow monitor & safe SVG diagram routes."""

from __future__ import annotations

import json

from fastapi.testclient import TestClient

from control_api.main import app

AUTH = {"Authorization": "Bearer test-token"}


def _client(monkeypatch):
    monkeypatch.setenv("CONTROL_API_BEARER_TOKEN", "test-token")
    return TestClient(app)


def test_workflow_routes_require_auth(monkeypatch):
    c = _client(monkeypatch)
    assert c.get("/v1/workflows/runs").status_code == 401
    assert c.get("/v1/workflows/abc/graph").status_code == 401
    assert c.get("/v1/diagrams/system_overview.svg").status_code == 401


def test_workflows_runs_channel_filter_and_unscoped(tmp_path, monkeypatch):
    from services.observability.run_trace import bind_run_trace, emit_route_decision

    monkeypatch.setenv("CLAWUPLOAD_TRACE_DIR", str(tmp_path / "traces"))
    monkeypatch.setenv("CLAWUPLOAD_CONTROL_RUNS_PATH", str(tmp_path / "control_runs.json"))
    monkeypatch.setenv("CLAWUPLOAD_CINEMA_GRAPH_DB", str(tmp_path / "cinema_graph.db"))

    with bind_run_trace("run-a", pipeline="shorts", channel="ALPHA"):
        emit_route_decision(task_type="llm", scene_index=0, chosen_backend="openrouter", reason="ok")
    with bind_run_trace("run-b", pipeline="long", channel="BETA"):
        emit_route_decision(task_type="llm", scene_index=0, chosen_backend="openrouter", reason="ok")
    with bind_run_trace("run-u", pipeline="movie", universe_id="demo"):
        emit_route_decision(task_type="llm", scene_index=0, chosen_backend="openrouter", reason="ok")

    c = _client(monkeypatch)
    r_alpha = c.get("/v1/workflows/runs?channel=ALPHA", headers=AUTH)
    assert r_alpha.status_code == 200
    assert [x["run_id"] for x in r_alpha.json()["runs"]] == ["run-a"]

    r_inc = c.get("/v1/workflows/runs?channel=ALPHA&include_unscoped=true", headers=AUTH)
    assert r_inc.status_code == 200
    ids = {x["run_id"] for x in r_inc.json()["runs"]}
    assert ids == {"run-a", "run-u"}

    r_graph = c.get("/v1/workflows/run-a/graph", headers=AUTH)
    assert r_graph.status_code == 200
    assert r_graph.json()["pipeline"] == "shorts"
    assert r_graph.json()["channel"] == "ALPHA"

    # Reject path traversal
    assert c.get("/v1/workflows/..%2Fsecret/graph", headers=AUTH).status_code in (400, 404)


def test_diagrams_svg_serving_and_sync_conflict_guard(monkeypatch):
    c = _client(monkeypatch)
    r_ok = c.get("/v1/diagrams/system_overview.svg", headers=AUTH)
    assert r_ok.status_code == 200
    assert "image/svg+xml" in r_ok.headers["content-type"]
    assert r_ok.headers.get("x-content-type-options") == "nosniff"
    assert "<svg" in r_ok.text

    # Reject invalid / traversal filenames
    assert c.get("/v1/diagrams/..%2Fsecrets.svg", headers=AUTH).status_code in (400, 404)
    assert c.get("/v1/diagrams/not_svg.txt", headers=AUTH).status_code == 400
    assert c.get("/v1/diagrams/missing_one.svg", headers=AUTH).status_code == 404

    # Refuse legacy overwrite of Archify SVGs
    r_sync = c.post("/v1/diagrams/sync", headers=AUTH)
    assert r_sync.status_code == 409
    assert "Archify" in r_sync.json()["detail"]


def test_approve_movie_gate_routes_langgraph_interrupt(tmp_path, monkeypatch):
    from services.production_harness.crew_graph import CinemaCrewGraph
    from services.universe.registry import UniverseRegistry

    db_path = tmp_path / "cinema_graph.db"
    uni_root = tmp_path / "universes"
    movies_root = tmp_path / "movies"
    monkeypatch.setenv("CLAWUPLOAD_CINEMA_GRAPH_DB", str(db_path))
    monkeypatch.setenv("CLAWUPLOAD_TRACE_DIR", str(tmp_path / "traces"))
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)

    reg = UniverseRegistry(root=uni_root)
    reg.init_universe("demo", display_name="Demo", style_prefix="film", auto_cast_policy="auto_all")
    reg.add_character("demo", "maya", display_name="Maya", immutable_traits="hair", outfits={"default": "coat"})

    run_dir = movies_root / "demo" / "run-lg-1"
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "manifest.json").write_text(json.dumps({"channel": "ALPHA"}), encoding="utf-8")

    CinemaCrewGraph(checkpoint_db=db_path, registry=reg).start(
        run_id="run-lg-1",
        universe_id="demo",
        premise="Premise",
        characters=["maya"],
        outfits={"maya": "default"},
        duration_sec=30.0,
        writer_fn=lambda _s: {"premise": "Premise", "scenes": [{"index": 0, "characters": ["maya"], "narration": "Hi"}]},
    )

    from services.control_plane.graph_inspector import inspect_workflow_graph

    before = inspect_workflow_graph("run-lg-1", universe_id="demo", movies_root=movies_root)
    assert before is not None and before["gate_source"] == "langgraph_interrupt"
