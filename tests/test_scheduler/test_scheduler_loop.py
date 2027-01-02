import json
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch

from core.state import StudioState
from scheduler.scheduler import StudioScheduler
from services.queue.tasks import run_shorts_pipeline_task


def test_sync_from_state_expires_only_elapsed_channel(tmp_path, monkeypatch):
    state_file = tmp_path / "studio_state.json"
    hb_file = tmp_path / "hb.json"
    monkeypatch.setenv("CLAWUPLOAD_SCHEDULER_HEARTBEAT_PATH", str(hb_file))

    st = StudioState(state_path=state_file)
    past = (datetime.now(timezone.utc) - timedelta(minutes=5)).isoformat()
    future = (datetime.now(timezone.utc) + timedelta(hours=4)).isoformat()
    st.set("scheduler.enabled", True)
    st.set(
        "scheduler.channels.ALPHA",
        {
            "enabled": True,
            "mode": "interval",
            "interval_minutes": 60,
            "keep_alive": {"mode": "until", "expires_at": past},
        },
    )
    st.set(
        "scheduler.channels.BETA",
        {
            "enabled": True,
            "mode": "interval",
            "interval_minutes": 60,
            "keep_alive": {"mode": "until", "expires_at": future},
        },
    )

    sched = StudioScheduler()
    try:
        with (
            patch("scheduler.scheduler.state", st),
            patch("scheduler.scheduler.get_shorts_playlists", return_value=[]),
            patch("scheduler.scheduler.list_topics_audit", return_value={"exhausted": False}),
        ):
            hb = sched.sync_from_state()
        assert st.get("scheduler.channels.ALPHA.enabled") is False
        assert st.get("scheduler.channels.BETA.enabled") is True
        assert hb["channels"]["ALPHA"]["status_label"] == "Stopped (timer expired)"
        assert hb["channels"]["BETA"]["enabled"] is True
        job_ids = {j["id"] for j in hb["jobs"]}
        assert "shorts_BETA" in job_ids
        assert "shorts_ALPHA" not in job_ids
    finally:
        sched.stop()


def test_legacy_playlist_cron_does_not_auto_enable_channel(tmp_path, monkeypatch):
    state_file = tmp_path / "studio_state.json"
    monkeypatch.setenv("CLAWUPLOAD_SCHEDULER_HEARTBEAT_PATH", str(tmp_path / "hb.json"))
    st = StudioState(state_path=state_file)
    st.set("scheduler.enabled", True)
    st.set("scheduler.channels", {})

    sched = StudioScheduler()
    try:
        with (
            patch("scheduler.scheduler.state", st),
            patch("scheduler.scheduler.get_shorts_playlists", return_value=[{"channel": "LEGACY", "schedule": "0 9 * * *"}]),
            patch("scheduler.scheduler.list_topics_audit", return_value={"exhausted": False}),
        ):
            hb = sched.sync_from_state()
        assert hb["jobs"] == []
    finally:
        sched.stop()


def test_celery_task_runs_isolated_channel_subprocess(monkeypatch):
    fake_res = MagicMock(returncode=0, stderr="")
    captured = {}

    def fake_run(cmd, env=None, **kwargs):
        captured["cmd"] = cmd
        captured["env"] = env or {}
        return fake_res

    with (
        patch("services.storage.channel_credentials.build_channel_process_env", return_value={"CLAWUPLOAD_CHANNEL_SCOPE": "ALPHA", "CLAWUPLOAD_ACTIVE_CHANNEL": "ALPHA"}),
        patch("services.queue.tasks.subprocess.run", side_effect=fake_run),
        patch("core.state.state.get_channel_setting", return_value=True),
        patch("utils.audio_options.resolve_include_music", return_value=False),
        patch("utils.audio_options.resolve_music_path", return_value=None),
    ):
        msg = run_shorts_pipeline_task.run("alpha")

    assert "ALPHA" in msg
    assert captured["env"]["CLAWUPLOAD_CHANNEL_SCOPE"] == "ALPHA"
    assert "control_api.run_worker" in captured["cmd"]
    payload = json.loads(captured["cmd"][captured["cmd"].index("--payload") + 1])
    assert payload["channel"] == "ALPHA"
