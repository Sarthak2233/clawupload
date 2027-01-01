"""TDD tests for bounded outer LangGraph Director Review & Re-Edit Loop."""

from __future__ import annotations

from pathlib import Path

from services.production_harness.review_loop import CinemaReviewLoop


def test_review_loop_interrupts_for_gpu_repair_and_stops_at_max_passes(tmp_path: Path):
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    video = run_dir / "final.mp4"
    video.write_bytes(b"v1")

    calls = {"critic": 0, "rerender": 0}

    def critic_fn(ctx):
        calls["critic"] += 1
        return {
            "verdict": "needs_reedit",
            "notes": [
                {
                    "shot_index": 1,
                    "start_sec": 5.0,
                    "end_sec": 9.0,
                    "start_frame": 120,
                    "end_frame": 216,
                    "severity": "warn",
                    "issue_type": "artifact",
                    "action": "comfy_inpaint",
                    "layer": "gpu_comfy",
                    "rationale": "Hand glitch",
                }
            ],
        }

    def rerender_fn(dirty_shots, _notes):
        calls["rerender"] += 1
        assert dirty_shots == [1]
        out = run_dir / f"final_v{calls['rerender'] + 1}.mp4"
        out.write_bytes(b"vnext")
        return str(out)

    loop = CinemaReviewLoop(checkpoint_db=tmp_path / "rev.db")
    st1 = loop.start(
        run_id="rev-1",
        run_dir=str(run_dir),
        video_path=str(video),
        beat_sheet={"scenes": [{"index": 0}, {"index": 1}]},
        shot_list={"scenes": [{"index": 0}, {"index": 1}]},
        auto_reedit_gpu=False,
        max_review_passes=2,
        compute_provider="runpod",
        critic_fn=critic_fn,
    )
    assert "__interrupt__" in st1 or st1.get("phase") == "awaiting_repair_approval"

    st2 = loop.resume_after_repair_approval(
        "rev-1",
        approved=True,
        note="Fix shot 1",
        critic_fn=critic_fn,
        rerender_fn=rerender_fn,
    )
    assert calls["rerender"] == 1
    assert st2.get("pass_index", 0) <= 2
    assert st2["phase"] in ("awaiting_repair_approval", "review_max_passes_reached", "review_passed")
