"""TDD tests for RunPod external watchdog and atomic session ledger."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from services.compute_hub.models import HubJob
from services.runpod.r2_mailbox import LocalMailbox
from services.runpod.watchdog import RunPodWatchdog


def test_watchdog_blocks_launch_when_over_cap(tmp_path: Path):
    api = MagicMock()
    mb = LocalMailbox(tmp_path / "r2")
    for i in range(200):
        mb.enqueue_job(HubJob(job_id=f"c{i}", project="clawupload", task_type="comfy_clip"))
    wd = RunPodWatchdog(api_client=api, mailbox=mb, sessions_path=tmp_path / "sessions.json")
    with pytest.raises(ValueError, match="max_session_usd"):
        wd.launch_batch_session(channel="ALPHA", gpu_key="h100_80gb", spot=False, max_session_usd=0.50)
    api.create_pod.assert_not_called()


def test_watchdog_terminates_expired_and_over_cap_pods(tmp_path: Path):
    api = MagicMock()
    api.terminate_pod.return_value = True
    mb = LocalMailbox(tmp_path / "r2")
    sessions_path = tmp_path / "sessions.json"
    wd = RunPodWatchdog(api_client=api, mailbox=mb, sessions_path=sessions_path)

    started_old = (datetime.now(timezone.utc) - timedelta(minutes=120)).isoformat()
    wd.record_session(
        pod_id="pod_old",
        channel="ALPHA",
        gpu_key="l40s",
        hourly_usd=0.79,
        max_session_usd=5.0,
        max_session_minutes=60,
        started_at=started_old,
    )
    actions = wd.check_and_enforce()
    assert len(actions) == 1
    assert actions[0]["pod_id"] == "pod_old"
    assert actions[0]["reason"] in {"max_session_minutes", "max_session_usd"}
    api.terminate_pod.assert_called_once_with("pod_old")

    # Reloaded session ledger marks pod terminated
    reloaded = RunPodWatchdog(api_client=api, mailbox=mb, sessions_path=sessions_path)
    assert reloaded.active_sessions() == []
    assert len(reloaded.history()) == 1


def test_emergency_stop_all_terminates_every_active_pod(tmp_path: Path):
    api = MagicMock()
    api.terminate_pod.return_value = True
    mb = LocalMailbox(tmp_path / "r2")
    wd = RunPodWatchdog(api_client=api, mailbox=mb, sessions_path=tmp_path / "sessions.json")
    wd.record_session(pod_id="p1", channel="A", gpu_key="l40s", hourly_usd=0.79, max_session_usd=5.0, max_session_minutes=90)
    wd.record_session(pod_id="p2", channel="B", gpu_key="h100_80gb", hourly_usd=2.29, max_session_usd=5.0, max_session_minutes=90)

    stopped = wd.emergency_stop_all()
    assert sorted(stopped) == ["p1", "p2"]
    assert api.terminate_pod.call_count == 2
    assert wd.active_sessions() == []
