from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from typing import Any

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger

from core.config import get_shorts_playlists
from core.logger import get_logger
from core.state import state
from scheduler.schedule_policy import (
    channel_status_label,
    compute_next_runs,
    effective_runs_today,
    get_channel_schedule,
    is_keep_alive_active,
    is_within_active_window,
    local_date_str,
    write_heartbeat,
)
from services.content.topic_store import list_topics_audit
from services.queue.tasks import run_shorts_pipeline_task

logger = get_logger(__name__)


class StudioScheduler:
    def __init__(self) -> None:
        self.scheduler = BackgroundScheduler()
        self._signature = ""

    def _collect_channel_names(self) -> list[str]:
        sched = state.get("scheduler") or {}
        names = {str(ch).strip().upper() for ch in (sched.get("channels") or {}).keys() if str(ch).strip()}
        for pl in get_shorts_playlists():
            if pl.get("schedule") and pl.get("channel"):
                names.add(str(pl["channel"]).strip().upper())
        return sorted(names)

    def _config_signature(self) -> str:
        sched = state.get("scheduler") or {}
        relevant = {
            "enabled": bool(sched.get("enabled", False)),
            "channels": {
                ch: {
                    k: v
                    for k, v in (cfg or {}).items()
                    if k not in ("runs_today", "runs_today_date", "last_run_at", "last_error")
                }
                for ch, cfg in sorted((sched.get("channels") or {}).items())
                if isinstance(cfg, dict)
            },
            "playlist_crons": [
                (p.get("channel"), p.get("schedule"))
                for p in get_shorts_playlists()
                if p.get("schedule")
            ],
        }
        return json.dumps(relevant, sort_keys=True)

    def _enqueue_channel(self, channel: str) -> None:
        """Guard-checked per-channel enqueue triggered by APScheduler."""
        ch = channel.strip().upper()
        state.reload()
        now = datetime.now(timezone.utc)
        global_enabled = bool(state.get("scheduler.enabled", False))
        cfg = get_channel_schedule(state.get("scheduler") or {}, ch)

        if not global_enabled or not cfg.get("enabled", False):
            return
        if not is_keep_alive_active(cfg, now):
            logger.info("Channel %s keep-alive expired; disabling channel schedule.", ch)
            cfg["enabled"] = False
            cfg["last_error"] = "Keep-alive timer expired"
            state.set(f"scheduler.channels.{ch}", cfg)
            return
        if cfg.get("skip_if_paused", True) and state.get_channel_setting(ch, "runtime_overrides.pause_all_uploads", False):
            logger.info("Skipping scheduled Short for %s (uploads paused).", ch)
            return
        if not is_within_active_window(cfg, now):
            logger.debug("Skipping scheduled Short for %s (outside active window).", ch)
            return
        cap = int(cfg.get("max_runs_per_day") or 0)
        count_today = effective_runs_today(cfg, now)
        if cap > 0 and count_today >= cap:
            logger.info("Skipping scheduled Short for %s (daily cap %d/%d hit).", ch, count_today, cap)
            return
        try:
            audit = list_topics_audit(ch)
            if audit.get("exhausted"):
                logger.warning("Skipping scheduled Short for %s (topics queue exhausted).", ch)
                cfg["last_error"] = "Topics queue exhausted"
                state.set(f"scheduler.channels.{ch}", cfg)
                return
        except Exception as exc:
            logger.debug("Topic audit check failed for %s: %s", ch, exc)

        run_shorts_pipeline_task.delay(ch)
        cfg["runs_today"] = count_today + 1
        cfg["runs_today_date"] = local_date_str(cfg, now)
        cfg["last_run_at"] = now.isoformat()
        cfg["last_error"] = None
        state.set(f"scheduler.channels.{ch}", cfg)
        logger.info("Enqueued scheduled Short for %s (run %d today).", ch, cfg["runs_today"])

    def _expire_elapsed_channels(self, now: datetime) -> None:
        channels = (state.get("scheduler") or {}).get("channels") or {}
        for ch, raw in list(channels.items()):
            if not isinstance(raw, dict) or not raw.get("enabled"):
                continue
            if not is_keep_alive_active(raw, now):
                logger.info("Keep-alive expired for channel %s; disabling.", ch)
                raw = dict(raw)
                raw["enabled"] = False
                raw["last_error"] = "Keep-alive timer expired"
                state.set(f"scheduler.channels.{str(ch).upper()}", raw)

    def sync_from_state(self) -> dict[str, Any]:
        """Reload StudioState from disk, expire elapsed keep-alives, update jobs & heartbeat."""
        state.reload()
        now = datetime.now(timezone.utc)
        self._expire_elapsed_channels(now)
        global_enabled = bool(state.get("scheduler.enabled", False))

        if not self.scheduler.running:
            self.scheduler.start()

        sig = self._config_signature()
        if sig != self._signature:
            self._signature = sig
            self._load_jobs()

        channel_hb: dict[str, Any] = {}
        pause_global = bool(state.get("runtime_overrides.pause_all_uploads", False))
        for ch in self._collect_channel_names():
            cfg = get_channel_schedule(state.get("scheduler") or {}, ch)
            topics_empty = False
            try:
                topics_empty = bool(list_topics_audit(ch).get("exhausted"))
            except Exception:
                topics_empty = False
            paused = bool(
                state.get_channel_setting(ch, "runtime_overrides.pause_all_uploads", pause_global)
            )
            label = channel_status_label(
                global_enabled=global_enabled,
                cfg=cfg,
                heartbeat_live=True,
                pause_all_uploads=paused,
                topics_exhausted=topics_empty,
                now_utc=now,
            )
            job = self.scheduler.get_job(f"shorts_{ch}")
            next_run = str(job.next_run_time.isoformat()) if job and job.next_run_time else None
            if not next_run:
                previews = compute_next_runs(cfg, now, count=1)
                next_run = previews[0] if (global_enabled and previews) else None
            channel_hb[ch] = {
                "enabled": bool(cfg.get("enabled", False)),
                "status_label": label,
                "next_run": next_run,
                "runs_today": effective_runs_today(cfg, now),
                "max_runs_per_day": int(cfg.get("max_runs_per_day") or 0),
                "last_run_at": cfg.get("last_run_at"),
                "last_error": cfg.get("last_error"),
            }

        payload = {
            "pid": os.getpid(),
            "running": self.scheduler.running,
            "global_enabled": global_enabled,
            "channels": channel_hb,
            "jobs": self.get_status()["jobs"],
        }
        write_heartbeat(payload)
        return payload

    def start(self) -> bool:
        """Start the background scheduler (never crashes when disabled)."""
        if not self.scheduler.running:
            self.scheduler.start()
        self.sync_from_state()
        logger.info("Studio Scheduler active (global_enabled=%s).", state.get("scheduler.enabled", False))
        return True

    def stop(self) -> bool:
        if self.scheduler.running:
            self.scheduler.shutdown(wait=False)
            logger.info("Studio Scheduler stopped.")
        return True

    def _load_jobs(self) -> None:
        self.scheduler.remove_all_jobs()
        if not state.get("scheduler.enabled", False):
            return

        for ch in self._collect_channel_names():
            cfg = get_channel_schedule(state.get("scheduler") or {}, ch)
            if not cfg.get("enabled", False):
                continue
            if cfg.get("mode") == "cron" and cfg.get("cron"):
                aw = cfg.get("active_window") or {}
                trigger = CronTrigger.from_crontab(str(cfg["cron"]), timezone=aw.get("timezone") or "UTC")
            else:
                minutes = max(15, int(cfg.get("interval_minutes") or 360))
                trigger = IntervalTrigger(minutes=minutes)

            self.scheduler.add_job(
                self._enqueue_channel,
                trigger=trigger,
                args=[ch],
                id=f"shorts_{ch}",
                name=f"Shorts: {ch}",
                misfire_grace_time=600,
                coalesce=True,
                max_instances=1,
            )
            logger.info("Scheduled Shorts channel '%s' -> %s", ch, trigger)

    def get_status(self) -> dict[str, Any]:
        return {
            "running": self.scheduler.running,
            "jobs": [
                {
                    "id": job.id,
                    "name": job.name,
                    "next_run": job.next_run_time.isoformat() if job.next_run_time else None,
                    "trigger": str(job.trigger),
                }
                for job in self.scheduler.get_jobs()
            ],
        }


# Singleton instance
studio_scheduler = StudioScheduler()
