"""Per-channel Shorts Farmer schedule policy, validation, window math, and heartbeat."""

from __future__ import annotations

import copy
import json
import os
import re
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from core.state import DEFAULT_DAYS, default_channel_scheduler

_TIME_RE = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")
HEARTBEAT_STALE_SECONDS = 45
MIN_INTERVAL_MINUTES = 15
_DAY_MAP = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]


class ScheduleValidationError(ValueError):
    pass


def heartbeat_path() -> Path:
    override = os.getenv("CLAWUPLOAD_SCHEDULER_HEARTBEAT_PATH", "").strip()
    if override:
        return Path(override)
    return Path("output") / "scheduler_heartbeat.json"


def _parse_iso(raw: str | None) -> datetime | None:
    if not raw or not str(raw).strip():
        return None
    text = str(raw).strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    dt = datetime.fromisoformat(text)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _get_zone(name: str | None) -> ZoneInfo:
    tz_name = (name or "UTC").strip() or "UTC"
    try:
        return ZoneInfo(tz_name)
    except ZoneInfoNotFoundError as exc:
        raise ScheduleValidationError(f"Unknown timezone: {tz_name!r}") from exc


def _parse_hhmm(raw: str) -> tuple[int, int]:
    m = _TIME_RE.match(str(raw or "").strip())
    if not m:
        raise ScheduleValidationError(f"Time must be HH:MM (24-hour), got {raw!r}")
    return int(m.group(1)), int(m.group(2))


def get_channel_schedule(scheduler_state: dict[str, Any] | None, channel: str) -> dict[str, Any]:
    """Return a merged, independent schedule profile for one channel."""
    ch = (channel or "").strip().upper()
    base = default_channel_scheduler()
    channels = (scheduler_state or {}).get("channels") or {}
    stored = channels.get(ch)
    if not isinstance(stored, dict):
        return base
    merged = copy.deepcopy(base)
    for k, v in stored.items():
        if k in ("active_window", "keep_alive") and isinstance(v, dict):
            merged[k].update(v)
        else:
            merged[k] = v
    return merged


def validate_channel_schedule(cfg: dict[str, Any]) -> dict[str, Any]:
    """Validate and normalize one channel's schedule profile (strictly user-controlled)."""
    out = copy.deepcopy(default_channel_scheduler())
    out["enabled"] = bool(cfg.get("enabled", False))

    mode = str(cfg.get("mode") or "interval").strip().lower()
    if mode not in ("interval", "cron"):
        raise ScheduleValidationError("mode must be 'interval' or 'cron'")
    out["mode"] = mode

    interval = int(cfg.get("interval_minutes") or 360)
    if interval < MIN_INTERVAL_MINUTES:
        raise ScheduleValidationError(f"interval_minutes must be at least {MIN_INTERVAL_MINUTES}")
    out["interval_minutes"] = interval

    cron = cfg.get("cron")
    if mode == "cron":
        cron_str = str(cron or "").strip()
        if not cron_str:
            raise ScheduleValidationError("cron expression required when mode is 'cron'")
        try:
            from apscheduler.triggers.cron import CronTrigger

            CronTrigger.from_crontab(cron_str)
        except Exception as exc:
            raise ScheduleValidationError(f"Invalid cron expression: {cron_str!r}") from exc
        out["cron"] = cron_str
    else:
        out["cron"] = str(cron).strip() if cron else None

    aw_in = cfg.get("active_window") or {}
    tz_name = str(aw_in.get("timezone") or out["active_window"]["timezone"]).strip() or "UTC"
    _get_zone(tz_name)
    start_str = str(aw_in.get("start") or "09:00").strip()
    end_str = str(aw_in.get("end") or "21:00").strip()
    _parse_hhmm(start_str)
    _parse_hhmm(end_str)
    raw_days = aw_in.get("days")
    if raw_days is None:
        days = list(DEFAULT_DAYS)
    else:
        days = [str(d).strip().lower()[:3] for d in raw_days if str(d).strip()]
        invalid = [d for d in days if d not in DEFAULT_DAYS]
        if invalid:
            raise ScheduleValidationError(f"Invalid day(s): {invalid}")
        if not days:
            raise ScheduleValidationError("Select at least one day of the week")
    out["active_window"] = {
        "enabled": bool(aw_in.get("enabled", False)),
        "start": start_str,
        "end": end_str,
        "days": days,
        "timezone": tz_name,
    }

    ka_in = cfg.get("keep_alive") or {}
    ka_mode = str(ka_in.get("mode") or "manual").strip().lower()
    if ka_mode not in ("manual", "duration", "until"):
        raise ScheduleValidationError("keep_alive.mode must be 'manual', 'duration', or 'until'")
    expires_at: str | None = None
    duration_hours: float | None = None
    if ka_mode == "duration":
        raw_hrs = ka_in.get("duration_hours")
        if raw_hrs is None or float(raw_hrs) <= 0:
            raise ScheduleValidationError("duration_hours must be > 0 when keep_alive.mode is 'duration'")
        duration_hours = float(raw_hrs)
        if ka_in.get("expires_at"):
            parsed = _parse_iso(str(ka_in["expires_at"]))
            expires_at = parsed.isoformat() if parsed else None
        else:
            expires_at = (datetime.now(timezone.utc) + timedelta(hours=duration_hours)).isoformat()
    elif ka_mode == "until":
        raw_exp = ka_in.get("expires_at")
        parsed = _parse_iso(str(raw_exp)) if raw_exp else None
        if not parsed:
            raise ScheduleValidationError("keep_alive.expires_at required when mode is 'until'")
        expires_at = parsed.isoformat()
    out["keep_alive"] = {
        "mode": ka_mode,
        "expires_at": expires_at,
        "duration_hours": duration_hours,
    }

    max_per_day = int(cfg.get("max_runs_per_day") or 0)
    if max_per_day < 0:
        raise ScheduleValidationError("max_runs_per_day cannot be negative")
    out["max_runs_per_day"] = max_per_day
    out["skip_if_paused"] = bool(cfg.get("skip_if_paused", True))

    # Preserve counters/metadata
    out["runs_today"] = int(cfg.get("runs_today") or 0)
    out["runs_today_date"] = cfg.get("runs_today_date")
    out["last_run_at"] = cfg.get("last_run_at")
    out["last_error"] = cfg.get("last_error")
    return out


def is_keep_alive_active(cfg: dict[str, Any], now_utc: datetime | None = None) -> bool:
    """Return True when channel keep-alive has not expired (manual mode never expires)."""
    ka = cfg.get("keep_alive") or {}
    mode = str(ka.get("mode") or "manual").lower()
    if mode == "manual":
        return True
    exp = _parse_iso(ka.get("expires_at"))
    if exp is None:
        return True
    now = now_utc or datetime.now(timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    return now < exp


def is_within_active_window(cfg: dict[str, Any], now_utc: datetime | None = None) -> bool:
    """Return True if now falls inside the channel's active window (handles midnight wrap)."""
    aw = cfg.get("active_window") or {}
    if not aw.get("enabled", False):
        return True
    tz = _get_zone(aw.get("timezone"))
    now = (now_utc or datetime.now(timezone.utc)).astimezone(tz)
    days = [str(d).lower()[:3] for d in (aw.get("days") or DEFAULT_DAYS)]
    sh, sm = _parse_hhmm(aw.get("start") or "09:00")
    eh, em = _parse_hhmm(aw.get("end") or "21:00")
    cur_min = now.hour * 60 + now.minute
    start_min = sh * 60 + sm
    end_min = eh * 60 + em
    day_code = _DAY_MAP[now.weekday()]

    if start_min <= end_min:
        return day_code in days and start_min <= cur_min < end_min

    # Overnight wrap-around (e.g. 22:00 -> 02:00)
    if cur_min >= start_min:
        return day_code in days
    if cur_min < end_min:
        prev_day = _DAY_MAP[(now.weekday() - 1) % 7]
        return prev_day in days
    return False


def local_date_str(cfg: dict[str, Any], now_utc: datetime | None = None) -> str:
    aw = cfg.get("active_window") or {}
    tz = _get_zone(aw.get("timezone"))
    return (now_utc or datetime.now(timezone.utc)).astimezone(tz).strftime("%Y-%m-%d")


def effective_runs_today(cfg: dict[str, Any], now_utc: datetime | None = None) -> int:
    today = local_date_str(cfg, now_utc)
    if cfg.get("runs_today_date") != today:
        return 0
    return int(cfg.get("runs_today") or 0)


def channel_status_label(
    *,
    global_enabled: bool,
    cfg: dict[str, Any],
    heartbeat_live: bool,
    pause_all_uploads: bool = False,
    topics_exhausted: bool = False,
    now_utc: datetime | None = None,
) -> str:
    now = now_utc or datetime.now(timezone.utc)
    if not global_enabled:
        return "Global off"
    if not cfg.get("enabled", False):
        if cfg.get("last_error") == "Keep-alive timer expired":
            return "Stopped (timer expired)"
        return "Disabled"
    if not is_keep_alive_active(cfg, now):
        return "Stopped (timer expired)"
    if cfg.get("skip_if_paused", True) and pause_all_uploads:
        return "Uploads paused"
    cap = int(cfg.get("max_runs_per_day") or 0)
    if cap > 0 and effective_runs_today(cfg, now) >= cap:
        return "Daily cap hit"
    if topics_exhausted:
        return "Topics empty"
    if not is_within_active_window(cfg, now):
        return "Outside window"
    if not heartbeat_live:
        return "Container offline"
    return "Running"


def compute_next_runs(
    cfg: dict[str, Any],
    now_utc: datetime | None = None,
    count: int = 3,
) -> list[str]:
    """Compute the next N eligible UTC ISO timestamps for one channel schedule."""
    if not cfg.get("enabled", False) or count <= 0:
        return []
    now = (now_utc or datetime.now(timezone.utc)).astimezone(timezone.utc)
    if not is_keep_alive_active(cfg, now):
        return []
    ka = cfg.get("keep_alive") or {}
    exp = _parse_iso(ka.get("expires_at")) if str(ka.get("mode") or "manual") != "manual" else None
    results: list[str] = []

    if cfg.get("mode") == "cron" and cfg.get("cron"):
        from apscheduler.triggers.cron import CronTrigger

        aw = cfg.get("active_window") or {}
        tz = _get_zone(aw.get("timezone"))
        trigger = CronTrigger.from_crontab(str(cfg["cron"]), timezone=tz)
        prev = None
        cursor = now
        for _ in range(200):
            nxt = trigger.get_next_fire_time(prev, cursor)
            if nxt is None:
                break
            nxt_utc = nxt.astimezone(timezone.utc)
            if exp and nxt_utc >= exp:
                break
            if is_within_active_window(cfg, nxt_utc):
                results.append(nxt_utc.isoformat())
                if len(results) >= count:
                    break
            prev = nxt
            cursor = nxt
        return results

    interval_min = max(MIN_INTERVAL_MINUTES, int(cfg.get("interval_minutes") or 360))
    step = timedelta(minutes=interval_min)
    candidate = now + step
    for _ in range(500):
        if exp and candidate >= exp:
            break
        if is_within_active_window(cfg, candidate):
            results.append(candidate.isoformat())
            if len(results) >= count:
                break
        candidate += step
    return results


def write_heartbeat(payload: dict[str, Any]) -> None:
    path = heartbeat_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    data = dict(payload)
    data["updated_at"] = datetime.now(timezone.utc).isoformat()
    fd, tmp_name = tempfile.mkstemp(prefix=".hb_", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_name, path)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def read_heartbeat(now_utc: datetime | None = None) -> dict[str, Any]:
    path = heartbeat_path()
    if not path.is_file():
        return {"live": False, "running": False, "channels": {}, "updated_at": None}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {"live": False, "running": False, "channels": {}, "updated_at": None}
    updated = _parse_iso(data.get("updated_at"))
    now = now_utc or datetime.now(timezone.utc)
    live = bool(updated and (now - updated).total_seconds() <= HEARTBEAT_STALE_SECONDS)
    data["live"] = live
    data.setdefault("channels", {})
    return data
