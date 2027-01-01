"""TDD tests for zero-egress R2 mailbox (using LocalMailbox backend for deterministic tests)."""

from __future__ import annotations

from pathlib import Path

import pytest

from services.compute_hub.models import HubJob
from services.runpod.r2_mailbox import (
    LocalMailbox,
    SecretInMailboxError,
    build_mailbox,
)


def test_mailbox_roundtrip_and_spot_resume_skips_completed_jobs(tmp_path: Path):
    mb = LocalMailbox(tmp_path / "r2")
    job = HubJob(job_id="clip_001", project="clawupload", task_type="comfy_clip", inputs={"prompt": "Hero walks"})
    mb.enqueue_job(job)

    pending = mb.list_pending_jobs()
    assert len(pending) == 1
    assert pending[0].job_id == "clip_001"
    assert mb.is_job_done("clip_001") is False

    # Worker uploads output + marks done
    local_out = tmp_path / "clip.mp4"
    local_out.write_bytes(b"MP4DATA")
    mb.upload_output(job, local_out, "clip.mp4")
    mb.mark_done(job, output_names=["clip.mp4"])

    assert mb.is_job_done("clip_001") is True
    assert mb.list_pending_jobs() == []

    # Re-enqueueing an already-done job skips automatically (Spot resume!)
    skipped = mb.enqueue_job(job, skip_if_done=True)
    assert skipped is False

    # Sync outputs locally and auto-clean R2 transit objects (stay under 10 GB free!)
    dest = tmp_path / "local_out"
    pulled = mb.sync_outputs_to_local(job, dest, cleanup_remote=True)
    assert len(pulled) == 1
    assert pulled[0].read_bytes() == b"MP4DATA"
    assert mb.list_outputs(job) == []


def test_mailbox_forbids_secrets_in_job_manifest(tmp_path: Path):
    mb = LocalMailbox(tmp_path / "r2")
    bad_job = HubJob(
        job_id="bad_001",
        project="clawupload",
        task_type="comfy_still",
        inputs={"prompt": "hi", "RUNPOD_API_KEY": "rp_leak"},
    )
    with pytest.raises(SecretInMailboxError):
        mb.enqueue_job(bad_job)


def test_build_mailbox_uses_local_mirror_when_r2_unconfigured(tmp_path: Path):
    mb = build_mailbox(local_dir=tmp_path / "mirror", r2_config={})
    assert isinstance(mb, LocalMailbox)


def test_local_mailbox_handles_non_writable_dir_gracefully_for_reads(tmp_path: Path, monkeypatch):
    ro = tmp_path / "ro_hub"
    ro.mkdir()
    orig_mkdir = Path.mkdir

    def fake_mkdir(self: Path, *args, **kwargs):
        if str(self).startswith(str(ro)):
            raise PermissionError(13, "Permission denied", str(self))
        return orig_mkdir(self, *args, **kwargs)

    monkeypatch.setattr(Path, "mkdir", fake_mkdir)
    mb = LocalMailbox(ro)
    assert mb.writable is False
    assert mb.list_pending_jobs() == []
    assert mb.list_done_jobs() == []
    assert mb.read_heartbeat().online is False
