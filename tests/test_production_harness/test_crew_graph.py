"""TDD tests for Cinema Crew Graph (checkpointing, gates, plot mandates) and Vision Critic."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch

from services.universe.registry import UniverseRegistry


def test_continuity_supervisor_warns_on_departed_pinned_and_plot_mandates():
    from services.cinema.continuity_supervisor import audit_continuity

    beat = {
        "scene_count": 2,
        "outfits": {"maya": "coat", "ghost": "suit"},
        "scenes": [
            {"index": 0, "focus_character": "ghost", "narration": "Ghost walks in today."},
            {"index": 1, "focus_character": "ghost", "narration": "Still here."},
        ],
    }
    shots = {
        "scenes": [
            {"index": 0, "focus_character": "ghost"},
            {"index": 1, "focus_character": "ghost"},
        ]
    }
    report = audit_continuity(
        beat_sheet=beat,
        shot_list=shots,
        outfits={"maya": "coat", "ghost": "suit"},
        character_statuses={"maya": "active", "ghost": "deceased"},
        pinned_characters=["maya"],
        plot_mandates=["Blackout hits Neo City in Act 1"],
    )
    joined = " ".join(report["warnings"]).lower()
    assert "deceased" in joined
    assert "maya" in joined
    assert "plot mandate" in joined or "blackout" in joined


def test_vision_critic_returns_verdict_and_falls_back_gracefully(tmp_path, monkeypatch):
    from services.production_harness.qc.vision_critic import review_keyframe_against_canon

    frame = tmp_path / "shot0.png"
    ref = tmp_path / "ref.png"
    frame.write_bytes(b"\x89PNG\r\n\x1a\nframe")
    ref.write_bytes(b"\x89PNG\r\n\x1a\nref")

    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    off = review_keyframe_against_canon(str(frame), [str(ref)], expected_prompt="Maya in coat")
    assert off["verdict"] == "pass"
    assert off["source"] == "skipped_no_api_key"

    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-test-123")
    mock_data = {
        "choices": [
            {
                "message": {
                    "content": json.dumps(
                        {
                            "verdict": "repair",
                            "issues": ["wrong jacket color"],
                            "revised_prompt": "Maya wearing charcoal trenchcoat",
                        }
                    )
                }
            }
        ]
    }
    with patch("services.production_harness.qc.vision_critic._post_vision", return_value=mock_data):
        res = review_keyframe_against_canon(str(frame), [str(ref)], expected_prompt="Maya in coat")
    assert res["verdict"] == "repair"
    assert "charcoal trenchcoat" in res["revised_prompt"]


def test_crew_graph_pauses_at_gate_a_and_resumes_without_rerunning_writer(tmp_path):
    from services.production_harness.crew_graph import CinemaCrewGraph

    reg = UniverseRegistry(root=tmp_path / "universes")
    reg.init_universe("city", display_name="City")
    reg.add_character("city", "maya", display_name="Maya", outfits={"coat": "dark coat"})
    reg.add_plot_mandate("city", summary="Power fails in Act 1.", scope="next_episode")

    ckpt_db = tmp_path / "cinema_graph.db"
    graph = CinemaCrewGraph(checkpoint_db=ckpt_db, registry=reg)

    writer_calls = {"n": 0}

    def fake_writer(state):
        writer_calls["n"] += 1
        return {
            "premise": state["premise"],
            "scene_count": 2,
            "outfits": {"maya": "coat"},
            "characters": ["maya"],
            "scenes": [
                {"index": 0, "focus_character": "maya", "narration": "Power fails in Act 1."},
                {"index": 1, "focus_character": "maya", "narration": "Maya lights a flare."},
            ],
        }

    state = graph.start(
        run_id="run-g1",
        universe_id="city",
        premise="Night watch",
        characters=["maya"],
        outfits={"maya": "coat"},
        duration_sec=60.0,
        render_mode="hybrid",
        plot_prompt="End with a cliffhanger on the rooftop.",
        writer_fn=fake_writer,
    )
    assert state["phase"] == "awaiting_story_approval"
    assert graph.backend == "langgraph"
    assert ckpt_db.is_file()
    assert writer_calls["n"] == 1
    assert "Power fails in Act 1." in state["active_plot_mandates"]
    assert "End with a cliffhanger on the rooftop." in state["active_plot_mandates"]

    # Resume from persisted LangGraph SqliteSaver checkpoint after human approves Gate A
    resumed = graph.resume_after_story_approval("run-g1", approved=True, note="Looks great")
    assert resumed["phase"] == "ready_for_render"
    assert resumed["approvals"]["Story"]["status"] == "approved"
    assert writer_calls["n"] == 1  # Did NOT re-run Screenwriter!


def test_crew_graph_vision_repair_stops_strictly_at_max_two_retries(tmp_path):
    from services.production_harness.crew_graph import run_keyframe_critic_loop

    calls = {"render": 0, "critic": 0}

    def always_repair_critic(shot_index, image_path, prompt):
        calls["critic"] += 1
        return {"verdict": "repair", "issues": ["drift"], "revised_prompt": f"{prompt} fixed"}

    def fake_render(shot_index, prompt):
        calls["render"] += 1
        p = tmp_path / f"s{shot_index}_{calls['render']}.png"
        p.write_bytes(b"png")
        return str(p)

    out = run_keyframe_critic_loop(
        shots=[{"index": 0, "prompt": "Maya"}],
        render_fn=fake_render,
        critic_fn=always_repair_critic,
        max_repairs=2,
    )
    assert out[0]["attempts"] == 3  # 1 initial + max 2 repairs
    assert calls["render"] == 3
    assert calls["critic"] == 3
    assert out[0]["final_verdict"] == "repair_exhausted"
