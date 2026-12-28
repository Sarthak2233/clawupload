from datetime import datetime, timedelta, timezone

import pytest

from scheduler.schedule_policy import (
    HEARTBEAT_STALE_SECONDS,
    ScheduleValidationError,
    channel_status_label,
    compute_next_runs,
    effective_runs_today,
    get_channel_schedule,
    is_keep_alive_active,
    is_within_active_window,
    read_heartbeat,
    validate_channel_schedule,
    write_heartbeat,
)


def test_per_channel_schedule_isolation():
    sched_state = {
        "enabled": True,
        "channels": {
            "ALPHA": {"enabled": True, "interval_minutes": 120},
        },
    }
    alpha = get_channel_schedule(sched_state, "alpha")
    beta = get_channel_schedule(sched_state, "beta")
    assert alpha["enabled"] is True
    assert alpha["interval_minutes"] == 120
    assert beta["enabled"] is False
    assert beta["interval_minutes"] == 360
    assert beta["keep_alive"]["mode"] == "manual"


def test_validate_interval_and_cron():
    with pytest.raises(ScheduleValidationError):
        validate_channel_schedule({"enabled": True, "mode": "interval", "interval_minutes": 5})

    with pytest.raises(ScheduleValidationError):
        validate_channel_schedule({"enabled": True, "mode": "cron", "cron": ""})

    with pytest.raises(ScheduleValidationError):
        validate_channel_schedule({"enabled": True, "mode": "cron", "cron": "not a cron"})

    valid = validate_channel_schedule({"enabled": True, "mode": "cron", "cron": "0 9 * * *"})
    assert valid["mode"] == "cron"
    assert valid["cron"] == "0 9 * * *"


def test_active_window_normal_and_midnight_wrap():
    normal = validate_channel_schedule(
        {
            "active_window": {
                "enabled": True,
                "start": "09:00",
                "end": "17:00",
                "days": ["mon"],
                "timezone": "UTC",
            }
        }
    )
    mon_10 = datetime(2026, 12, 28, 10, 0, tzinfo=timezone.utc)  # Monday
    mon_18 = datetime(2026, 12, 28, 18, 0, tzinfo=timezone.utc)
    tue_10 = datetime(2026, 12, 29, 10, 0, tzinfo=timezone.utc)
    assert is_within_active_window(normal, mon_10) is True
    assert is_within_active_window(normal, mon_18) is False
    assert is_within_active_window(normal, tue_10) is False

    wrap = validate_channel_schedule(
        {
            "active_window": {
                "enabled": True,
                "start": "22:00",
                "end": "02:00",
                "days": ["mon"],
                "timezone": "UTC",
            }
        }
    )
    mon_23 = datetime(2026, 12, 28, 23, 0, tzinfo=timezone.utc)
    tue_01 = datetime(2026, 12, 29, 1, 0, tzinfo=timezone.utc)
    tue_03 = datetime(2026, 12, 29, 3, 0, tzinfo=timezone.utc)
    assert is_within_active_window(wrap, mon_23) is True
    assert is_within_active_window(wrap, tue_01) is True
    assert is_within_active_window(wrap, tue_03) is False


def test_keep_alive_modes_and_expiry():
    now = datetime(2026, 12, 28, 12, 0, tzinfo=timezone.utc)
    manual = validate_channel_schedule({"keep_alive": {"mode": "manual"}})
    assert is_keep_alive_active(manual, now + timedelta(days=365)) is True

    dur = validate_channel_schedule({"keep_alive": {"mode": "duration", "duration_hours": 2}})
    assert dur["keep_alive"]["expires_at"] is not None

    past = (now - timedelta(minutes=1)).isoformat()
    until_past = validate_channel_schedule({"enabled": True, "keep_alive": {"mode": "until", "expires_at": past}})
    assert is_keep_alive_active(until_past, now) is False
    assert (
        channel_status_label(global_enabled=True, cfg=until_past, heartbeat_live=True, now_utc=now)
        == "Stopped (timer expired)"
    )


def test_compute_next_runs_and_daily_cap():
    now = datetime(2026, 12, 28, 8, 0, tzinfo=timezone.utc)  # Monday
    cfg = validate_channel_schedule(
        {
            "enabled": True,
            "mode": "interval",
            "interval_minutes": 60,
            "active_window": {
                "enabled": True,
                "start": "09:00",
                "end": "11:30",
                "days": ["mon"],
                "timezone": "UTC",
            },
            "max_runs_per_day": 2,
            "runs_today": 2,
            "runs_today_date": "2026-12-28",
        }
    )
    assert effective_runs_today(cfg, now) == 2
    assert effective_runs_today(cfg, now + timedelta(days=1)) == 0
    assert (
        channel_status_label(global_enabled=True, cfg=cfg, heartbeat_live=True, now_utc=now)
        == "Daily cap hit"
    )
    next_runs = compute_next_runs(cfg, now, count=2)
    assert len(next_runs) == 2
    assert next_runs[0].startswith("2026-12-28T09:00:00")
    assert next_runs[1].startswith("2026-12-28T10:00:00")


def test_heartbeat_staleness(tmp_path, monkeypatch):
    hb_file = tmp_path / "hb.json"
    monkeypatch.setenv("CLAWUPLOAD_SCHEDULER_HEARTBEAT_PATH", str(hb_file))
    assert read_heartbeat()["live"] is False
    write_heartbeat({"running": True, "channels": {"ALPHA": {"enabled": False}}})
    fresh = read_heartbeat()
    assert fresh["live"] is True
    assert fresh["running"] is True
    stale_now = datetime.now(timezone.utc) + timedelta(seconds=HEARTBEAT_STALE_SECONDS + 5)
    assert read_heartbeat(stale_now)["live"] is False
