"""TDD tests for provider-aware cost_gate fixing RunPod vs. OpenRouter cap mismatch."""

from __future__ import annotations

from pathlib import Path

from services.cinema.provider_cost_gate import evaluate_movie_cost_gate
from services.compute_hub.models import HubJob
from services.production_harness.crew_graph import CinemaCrewGraph
from services.universe.registry import UniverseRegistry


def test_11min_all_video_blocked_on_openrouter_but_allowed_on_runpod_480p():
    or_gate = evaluate_movie_cost_gate(
        duration_sec=660,
        scene_count=22,
        render_mode="all_video",
        resolution="480p",
        compute_provider="openrouter",
        max_movie_cost_usd=20.0,
        max_session_usd=5.0,
    )
    assert or_gate.provider == "openrouter"
    assert or_gate.within_cap is False
    assert or_gate.estimated_usd > 20.0

    rp_gate = evaluate_movie_cost_gate(
        duration_sec=660,
        scene_count=22,
        render_mode="all_video",
        resolution="480p",
        compute_provider="runpod",
        gpu_key="rtx_4090",
        max_movie_cost_usd=20.0,
        max_session_usd=5.0,
    )
    assert rp_gate.provider == "runpod"
    assert rp_gate.within_cap is True
    assert rp_gate.estimated_usd < 2.0
    assert rp_gate.openrouter_equivalent_usd > rp_gate.estimated_usd
    assert rp_gate.savings_pct > 70.0


def test_runpod_over_session_cap_is_blocked():
    repair_jobs = [HubJob(job_id=f"c{i}", project="clawupload", task_type="comfy_clip") for i in range(60)]
    gate = evaluate_movie_cost_gate(
        duration_sec=300,
        scene_count=10,
        render_mode="all_video",
        resolution="720p",
        compute_provider="runpod",
        gpu_key="h100_80gb",
        max_session_usd=1.0,
        repair_jobs=repair_jobs,
    )
    assert gate.within_cap is False
    assert gate.reason == "exceeds_runpod_session_cap"


def test_crew_graph_cost_gate_uses_active_provider(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("CLAWUPLOAD_COMPUTE_PROVIDER", "runpod")
    uni = tmp_path / "u1"
    (uni / "characters").mkdir(parents=True)
    (uni / "universe.yaml").write_text("display_name: U1\ndefault_aspect_ratio: '16:9'\n", encoding="utf-8")
    (uni / "characters" / "hero.yaml").write_text(
        "display_name: Hero\nimmutable_traits: tall\noutfits:\n  default: coat\n", encoding="utf-8"
    )
    reg = UniverseRegistry(root=tmp_path)
    graph = CinemaCrewGraph(checkpoint_db=tmp_path / "cg.db", registry=reg)

    def fake_writer(state):
        return {
            "premise": state["premise"],
            "scene_count": 2,
            "outfits": {"hero": "default"},
            "characters": ["hero"],
            "scenes": [
                {"index": 0, "narration": "One.", "focus_character": "hero"},
                {"index": 1, "narration": "Two.", "focus_character": "hero"},
            ],
        }

    out = graph.start(
        run_id="r-rp",
        universe_id="u1",
        premise="Test runpod cap",
        characters=["hero"],
        outfits={"hero": "default"},
        duration_sec=660,
        render_mode="all_video",
        writer_fn=fake_writer,
    )
    assert out["phase"] != "blocked_budget_cap"
    assert out["cost_gate_decision"]["provider"] == "runpod"
