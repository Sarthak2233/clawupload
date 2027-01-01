"""TDD tests for timeline_map, edit_notes, Director Critic fallback, and FFmpeg CPU patcher."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

from services.cinema.director_critic import critique_movie_render
from services.cinema.edit_notes import build_timeline_map
from services.cinema.ffmpeg_patcher import apply_cpu_edit_notes


def test_build_timeline_map_computes_exact_seconds_and_frames():
    shot_list = {
        "scenes": [
            {"index": 0, "duration": 4.0, "shot_size": "WS", "focus_character": "maya"},
            {"index": 1, "duration": 5.5, "shot_size": "CU", "focus_character": "maya"},
        ]
    }
    tmap = build_timeline_map(shot_list, fps=24.0)
    assert len(tmap) == 2
    assert tmap[0]["start_sec"] == 0.0
    assert tmap[0]["end_sec"] == 4.0
    assert tmap[0]["start_frame"] == 0
    assert tmap[0]["end_frame"] == 96
    assert tmap[1]["start_sec"] == 4.0
    assert tmap[1]["end_sec"] == 9.5
    assert tmap[1]["start_frame"] == 96
    assert tmap[1]["end_frame"] == 228


def test_director_critic_supports_custom_critic_and_offline_fallback(tmp_path: Path, monkeypatch):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    video = tmp_path / "final_v1.mp4"
    video.write_bytes(b"fake-mp4")
    shot_list = {"scenes": [{"index": 0, "shot_size": "CU", "eyeline": "screen_left"}]}
    tmap = build_timeline_map(shot_list, fps=24.0)

    def fake_critic(ctx):
        return {
            "verdict": "needs_reedit",
            "notes": [
                {
                    "shot_index": 0,
                    "start_sec": 0.0,
                    "end_sec": 5.0,
                    "start_frame": 0,
                    "end_frame": 120,
                    "severity": "warn",
                    "issue_type": "identity_drift",
                    "action": "comfy_ipadapter",
                    "layer": "gpu_comfy",
                    "params": {},
                    "prompt_patch": "keep silver earring visible",
                    "rationale": "Face drifted slightly in close-up",
                },
                {
                    "shot_index": 0,
                    "start_sec": 0.0,
                    "end_sec": 5.0,
                    "start_frame": 0,
                    "end_frame": 120,
                    "severity": "info",
                    "issue_type": "pacing",
                    "action": "trim_tail",
                    "layer": "ffmpeg_cpu",
                    "params": {"trim_sec": 1.0},
                    "rationale": "Hold drags at tail",
                },
            ],
        }

    plan = critique_movie_render(
        run_dir=tmp_path,
        video_path=str(video),
        beat_sheet={"scenes": [{"index": 0, "narration": "Hi."}]},
        shot_list=shot_list,
        timeline_map=tmap,
        pass_index=1,
        critic_fn=fake_critic,
        extract_frames=False,
    )
    assert plan.verdict == "needs_reedit"
    assert len(plan.cpu_notes) == 1
    assert len(plan.gpu_notes) == 1
    assert plan.dirty_shots == [0]
    assert (tmp_path / "edit_notes_v1.json").is_file()

    # Deterministic offline fallback never crashes when OpenRouter key is absent
    fb = critique_movie_render(
        run_dir=tmp_path,
        video_path="",
        beat_sheet={"scenes": [{"index": 0, "narration": "Hi."}]},
        shot_list=shot_list,
        timeline_map=tmap,
        pass_index=2,
        extract_frames=False,
        lipsync_pending_shots=[0],
    )
    assert fb.verdict == "needs_reedit"
    assert any(n.action == "musetalk_lipsync" for n in fb.gpu_notes)


def test_ffmpeg_patcher_applies_cpu_fixes_without_clobbering_original(tmp_path: Path):
    clip = tmp_path / "scene_000.mp4"
    clip.write_bytes(b"orig")
    notes = [
        {"shot_index": 0, "action": "trim_tail", "layer": "ffmpeg_cpu", "params": {"trim_sec": 0.5}},
        {"shot_index": 0, "action": "audio_slip", "layer": "ffmpeg_cpu", "params": {"delta_ms": -120}},
        {"shot_index": 0, "action": "color_grade", "layer": "ffmpeg_cpu", "params": {"lut": "teal_amber_noir"}},
    ]

    def fake_run(cmd, **_kwargs):
        Path(cmd[-1]).write_bytes(b"patched")
        m = MagicMock()
        m.returncode = 0
        m.stderr = ""
        return m

    with patch("services.cinema.ffmpeg_patcher.subprocess.run", side_effect=fake_run) as mock_run:
        patched = apply_cpu_edit_notes(str(tmp_path), notes)
    assert patched == [0]
    assert clip.read_bytes() == b"orig"
    assert (tmp_path / "scene_000_patched.mp4").read_bytes() == b"patched"
    assert mock_run.call_count == 1
