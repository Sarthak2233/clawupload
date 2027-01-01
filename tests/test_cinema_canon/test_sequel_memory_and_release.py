"""TDD tests for sequel memory prompt injection (Hub + OpenRouter + non-LangGraph + LangGraph) and edit/resume flow."""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from services.cinema.duration_budgeter import compute_budget
from services.cinema.llm_orchestrator import _request_llm_beat_sheet, build_beat_sheet
from services.cinema.sequel_memory import record_completed_episode
from services.production_harness.crew_graph import CinemaCrewGraph
from services.production_harness.director import ProductionDirector
from services.universe.registry import UniverseRegistry
from services.universe.schema import EpisodeLogEntry


def test_prior_episodes_context_sent_to_hub_before_openrouter(monkeypatch, tmp_path):
    reg = UniverseRegistry(root=tmp_path / "universes")
    reg.init_universe("saga", owner_channel="ALPHA", story_mode="limited_series", planned_episodes=2)
    bible = reg.load_bible("saga")
    budget = compute_budget(60.0, {"max_duration_seconds": 60.0})

    captured: dict[str, str] = {}

    def _fake_hub(system, user_content, task_label="", max_tokens=0):
        captured["user_content"] = user_content
        return None  # force fallthrough

    monkeypatch.setattr("services.compute_hub.llm_hook.try_hub_llm", _fake_hub)
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)

    _request_llm_beat_sheet(
        premise="Episode two begins.",
        budget=budget,
        universe_id="saga",
        characters=["maya"],
        outfits={"maya": "default"},
        bible=bible,
        series_id=None,
        plot_mandates=["Introduce Zara"],
        prior_episodes_context="Episode 1: Pilot — Maya left Mars.\nEnding directive: FINAL PART (2 of 2).",
    )
    assert "user_content" in captured
    assert "Introduce Zara" in captured["user_content"]
    assert "Previously on this universe" in captured["user_content"]
    assert "Episode 1: Pilot" in captured["user_content"]
    assert "FINAL PART (2 of 2)" in captured["user_content"]
    assert captured["user_content"].index("Introduce Zara") < captured["user_content"].index("Previously on this universe")


def test_deterministic_beat_sheet_stamps_story_metadata(tmp_path):
    reg = UniverseRegistry(root=tmp_path / "universes")
    reg.init_universe("solo", owner_channel="ALPHA", story_mode="standalone")
    bible = reg.load_bible("solo")
    budget = compute_budget(60.0, {"max_duration_seconds": 60.0})
    sheet = build_beat_sheet(
        premise="One complete film.",
        budget=budget,
        universe_id="solo",
        characters=["maya"],
        outfits={"maya": "default"},
        bible=bible,
        force_stub=True,
        story_mode="standalone",
        episode_number=1,
        planned_episodes=1,
    )
    assert sheet["story_mode"] == "standalone"
    assert sheet["episode_number"] == 1
    assert sheet["planned_episodes"] == 1


def test_director_non_langgraph_and_completed_universe_guard(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    reg = UniverseRegistry()
    reg.init_universe("uni", owner_channel="ALPHA", story_mode="standalone")
    reg.add_character("uni", "maya", display_name="Maya")

    captured_prior: list[str | None] = []
    real_build = build_beat_sheet

    def _spy_build(**kwargs):
        captured_prior.append(kwargs.get("prior_episodes_context"))
        return real_build(**{**kwargs, "force_stub": True})

    monkeypatch.setattr("services.production_harness.director.build_beat_sheet", _spy_build)
    monkeypatch.setenv("CLAWUPLOAD_CINEMA_BEAT_STUB", "1")

    pipeline = SimpleNamespace(
        config={"duration_budget_sec": 60, "render_mode": "hybrid"},
        universe_id="uni",
        premise="Solo story.",
        channel="ALPHA",
        characters=["maya"],
        outfits={"maya": "default"},
        series_id=None,
        review_only=True,
        dry_run=False,
        profile="movie_pilot_90s",
        run_id="run-ep1",
    )
    ProductionDirector(pipeline).execute(resume=False)
    assert captured_prior and captured_prior[0] is not None
    assert "COMPLETE STANDALONE FILM" in captured_prior[0]

    manifest_path = tmp_path / "output" / "movies" / "uni" / "run-ep1" / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["channel"] == "ALPHA"
    assert manifest["story_mode"] == "standalone"
    assert manifest["episode_number"] == 1
    assert manifest["planned_episodes"] == 1
    assert manifest["release_state"] == "draft"
    # review_only MUST NOT record episode log or lock universe completed
    assert reg.read_episode_log("uni") == []
    assert reg.load_bible("uni").universe_status == "active"

    # Record completion cleanly -> locks standalone universe
    beat = json.loads((tmp_path / "output" / "movies" / "uni" / "run-ep1" / "beat_sheet.json").read_text())
    record_completed_episode("uni", "run-ep1", beat, registry=reg)
    assert reg.load_bible("uni").universe_status == "completed"

    # Starting another run on completed standalone MUST fail loudly
    p2 = SimpleNamespace(**{**pipeline.__dict__, "run_id": "run-ep2"})
    with pytest.raises(ValueError, match="completed"):
        ProductionDirector(p2).execute(resume=False)


def test_director_attempt_render_records_episode_only_on_real_completion(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    reg = UniverseRegistry()
    reg.init_universe("arc", owner_channel="ALPHA", story_mode="limited_series", planned_episodes=2)
    reg.add_character("arc", "maya", display_name="Maya")

    # Save edited beat sheet and verify resume reads it from disk and records episode log on real render
    pipeline = SimpleNamespace(
        config={"duration_budget_sec": 60, "render_mode": "hybrid", "override_budget_cap": True},
        universe_id="arc",
        premise="Part one.",
        channel="ALPHA",
        characters=["maya"],
        outfits={"maya": "default"},
        series_id=None,
        review_only=True,
        dry_run=False,
        profile="movie_pilot_90s",
        run_id="arc-r1",
    )
    ProductionDirector(pipeline).execute(resume=False)
    out_dir = tmp_path / "output" / "movies" / "arc" / "arc-r1"

    # Edit script on disk and approve Story gate
    beat = json.loads((out_dir / "beat_sheet.json").read_text(encoding="utf-8"))
    beat["title"] = "Edited Title"
    beat["scenes"][0]["narration"] = "Edited opening line."
    (out_dir / "beat_sheet.json").write_text(json.dumps(beat), encoding="utf-8")

    from services.production_harness.approvals import approve_stage

    approve_stage(str(out_dir), "Story", by="test")
    approve_stage(str(out_dir), "CanonRefs", by="test")

    seen_titles: list[str] = []

    def _fake_compose(**kwargs):
        seen_titles.append(kwargs["beat_sheet"]["title"])
        final = out_dir / "final.mp4"
        final.write_bytes(b"mp4")
        return str(final)

    monkeypatch.setattr("services.production_harness.director.compose_movie_mp4", _fake_compose)
    monkeypatch.setattr(
        "services.production_harness.director.run_master_qc",
        lambda **kwargs: {"status": "pass", "issues": []},
    )
    monkeypatch.setattr("services.production_harness.director.resolve_visual_backend", lambda *_a, **_k: object())
    monkeypatch.setattr(
        "services.production_harness.director.CapabilityResolver.resolve",
        lambda self: SimpleNamespace(
            can_start_render=True,
            effective_backend="placeholder",
            warnings=[],
            blocked_reason=None,
        ),
    )

    pipeline.review_only = False
    ProductionDirector(pipeline).execute(resume=True)

    assert seen_titles == ["Edited Title"]
    log = reg.read_episode_log("arc")
    assert len(log) == 1
    assert log[0].title == "Edited Title"
    manifest = json.loads((out_dir / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["release_state"] == "completed"


def test_crew_graph_injects_channel_and_prior_episodes_context(tmp_path):
    reg = UniverseRegistry(root=tmp_path / "universes")
    reg.init_universe("cg", owner_channel="ALPHA", story_mode="limited_series", planned_episodes=2)
    reg.add_character("cg", "maya", display_name="Maya")
    reg.append_episode_log(
        "cg",
        EpisodeLogEntry(episode_number=0, run_id="prev", title="Pilot", summary="Maya woke up."),
    )

    seen_state: dict = {}

    def _fake_writer(st: dict) -> dict:
        seen_state.update(st)
        return {
            "title": "Ep 2",
            "premise": "Next",
            "scene_count": 1,
            "outfits": {"maya": "default"},
            "scenes": [{"index": 0, "narration": "Continue.", "focus_character": "maya", "outfit": "default"}],
        }

    graph = CinemaCrewGraph(checkpoint_db=tmp_path / "graph.db", registry=reg)
    graph.start(
        run_id="cg-ep2",
        universe_id="cg",
        premise="Next",
        characters=["maya"],
        outfits={"maya": "default"},
        duration_sec=30.0,
        channel="ALPHA",
        writer_fn=_fake_writer,
    )
    assert seen_state["channel"] == "ALPHA"
    assert "Episode 1: Pilot" in seen_state["prior_episodes_context"]
    assert "FINAL PART (2 of 2)" in seen_state["prior_episodes_context"]
