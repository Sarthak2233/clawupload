"""TDD tests for RunPod producer bridge (LocalMailbox round-trip + dirty-only repair enqueue)."""

from __future__ import annotations

from pathlib import Path

from services.runpod.producer_bridge import enqueue_movie_batch, sync_movie_outputs
from services.runpod.r2_mailbox import LocalMailbox
from services.runpod.watchdog import RunPodWatchdog


def test_enqueue_sync_and_dirty_only_repair_round_trip(tmp_path: Path):
    mb = LocalMailbox(tmp_path / "mailbox")
    run_dir = tmp_path / "movie"
    run_dir.mkdir()
    temp_root = tmp_path / "temp_movie"
    beat_sheet = {
        "scenes": [
            {"index": 0, "visual_prompt": "Wide harbor night", "narration": "One."},
            {"index": 1, "visual_prompt": "Maya close-up", "narration": "Two."},
        ]
    }
    shot_list = {
        "scenes": [
            {"index": 0, "media": "video", "shot_size": "WS"},
            {"index": 1, "media": "video", "shot_size": "CU"},
        ]
    }

    draft = enqueue_movie_batch(
        run_id="m1",
        beat_sheet=beat_sheet,
        shot_list=shot_list,
        mailbox=mb,
        resolution="480p",
    )
    assert draft["enqueued"] == 4  # 2 stills + 2 clips
    pending = mb.list_pending_jobs()
    assert len(pending) == 4
    # Confirm zero secrets in any enqueued manifest
    for p in (tmp_path / "mailbox" / "jobs" / "pending").glob("*.json"):
        txt = p.read_text(encoding="utf-8").lower()
        assert "api_key" not in txt and "secret" not in txt

    # Simulate worker finishing one still + one clip
    out_src = tmp_path / "fake.mp4"
    out_src.write_bytes(b"mp4-bytes")
    clip_job = next(j for j in pending if j.task_type == "comfy_clip" and j.inputs.get("shot_index") == 1)
    mb.upload_output(clip_job, out_src, "scene_001.mp4")
    mb.mark_done(clip_job, output_names=["scene_001.mp4"])

    synced = sync_movie_outputs(run_id="m1", dest_root=temp_root, mailbox=mb, cleanup_remote=True)
    assert synced["files_synced"] == 1
    assert (temp_root / "clips" / "scene_001.mp4").read_bytes() == b"mp4-bytes"

    # Dirty-only repair enqueue submits ONLY shot 1 with specialized ComfyUI task type
    rep = enqueue_movie_batch(
        run_id="m1",
        beat_sheet=beat_sheet,
        shot_list=shot_list,
        mailbox=mb,
        dirty_shots={1},
        edit_notes=[
            {
                "shot_index": 1,
                "action": "comfy_ipadapter",
                "layer": "gpu_comfy",
                "prompt_patch": "match silver earring",
            }
        ],
    )
    assert rep["enqueued"] == 1
    rep_job = [j for j in mb.list_pending_jobs() if j.task_type == "comfy_ipadapter"]
    assert len(rep_job) == 1
    assert rep_job[0].inputs["shot_index"] == 1
    assert rep_job[0].inputs["prompt_patch"] == "match silver earring"


def test_watchdog_resolves_worker_image_override(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("CLAWUPLOAD_RUNPOD_WORKER_IMAGE", "ghcr.io/me/claw-worker:cu128")
    captured = {}

    class _FakeApi:
        api_key = "rp_test"

        def create_pod(self, spec):
            captured["image"] = spec.image
            return {"id": "pod-99"}

    mb = LocalMailbox(tmp_path / "mb")
    from services.compute_hub.models import HubJob

    mb.enqueue_job(HubJob(job_id="j1", project="clawupload", task_type="comfy_still"))
    wd = RunPodWatchdog(api_client=_FakeApi(), mailbox=mb, sessions_path=tmp_path / "sess.json")
    wd.launch_batch_session(channel="TEST", gpu_key="rtx_5090", max_session_usd=5.0)
    assert captured["image"] == "ghcr.io/me/claw-worker:cu128"
