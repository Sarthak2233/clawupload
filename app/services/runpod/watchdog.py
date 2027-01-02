"""External RunPod wallet-protection watchdog and atomic session spend ledger."""

from __future__ import annotations

import json
import os
import tempfile
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from core.logger import get_logger
from services.runpod.api_client import PodSpec, RunPodApiClient, load_runpod_profiles, pick_gpu_candidate
from services.runpod.batch_planner import build_batch_plan
from services.runpod.r2_mailbox import MailboxProtocol, build_mailbox

logger = get_logger(__name__)

DEFAULT_SESSIONS_PATH = Path("output/runpod_sessions.json")


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _elapsed_minutes(started_at: str) -> float:
    try:
        dt = datetime.fromisoformat(started_at.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return max(0.0, (datetime.now(timezone.utc) - dt).total_seconds() / 60.0)
    except Exception:
        return 0.0


class RunPodWatchdog:
    """Tracks RunPod batch pods, blocks over-cap launches, and force-terminates orphans."""

    def __init__(
        self,
        *,
        api_client: RunPodApiClient | None,
        mailbox: MailboxProtocol,
        sessions_path: Path | str = DEFAULT_SESSIONS_PATH,
    ) -> None:
        self.api_client = api_client
        self.mailbox = mailbox
        self.sessions_path = Path(sessions_path)
        self._lock = threading.Lock()
        self._sessions: list[dict[str, Any]] = []
        self._load()

    def _load(self) -> None:
        if not self.sessions_path.is_file():
            return
        try:
            raw = json.loads(self.sessions_path.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                self._sessions = list(raw.get("sessions") or [])
        except Exception as exc:
            logger.warning("Failed reading RunPod sessions ledger %s: %s", self.sessions_path, exc)

    def _persist(self) -> None:
        self.sessions_path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(prefix=".rp_sess_", suffix=".tmp", dir=str(self.sessions_path.parent))
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump({"sessions": self._sessions, "updated_at": _now_iso()}, f, indent=2)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp_name, self.sessions_path)
        except Exception:
            if os.path.exists(tmp_name):
                try:
                    os.unlink(tmp_name)
                except OSError:
                    pass
            raise

    def record_session(
        self,
        *,
        pod_id: str,
        channel: str | None,
        gpu_key: str,
        hourly_usd: float,
        max_session_usd: float,
        max_session_minutes: int,
        storage_mode: str = "ephemeral",
        started_at: str | None = None,
    ) -> dict[str, Any]:
        rec: dict[str, Any] = {
            "pod_id": pod_id,
            "channel": (channel or "").strip().upper() or None,
            "gpu_key": gpu_key,
            "hourly_usd": round(float(hourly_usd), 4),
            "max_session_usd": round(float(max_session_usd), 2),
            "max_session_minutes": int(max_session_minutes),
            "storage_mode": storage_mode,
            "status": "running",
            "started_at": started_at or _now_iso(),
            "ended_at": None,
            "end_reason": None,
            "estimated_usd": 0.0,
        }
        with self._lock:
            self._sessions.append(rec)
            self._persist()
        return rec

    def active_sessions(self, *, channel: str | None = None) -> list[dict[str, Any]]:
        want = (channel or "").strip().upper() or None
        out: list[dict[str, Any]] = []
        for s in self._sessions:
            if s.get("status") != "running":
                continue
            if want is not None and (str(s.get("channel") or "").strip().upper() != want):
                continue
            elapsed = _elapsed_minutes(str(s.get("started_at") or ""))
            burned = round((elapsed / 60.0) * float(s.get("hourly_usd") or 0.0), 4)
            copy = dict(s)
            copy["elapsed_minutes"] = round(elapsed, 2)
            copy["estimated_usd"] = burned
            out.append(copy)
        return out

    def history(self, limit: int = 25, *, channel: str | None = None) -> list[dict[str, Any]]:
        want = (channel or "").strip().upper() or None
        rows = self._sessions
        if want is not None:
            rows = [s for s in rows if str(s.get("channel") or "").strip().upper() == want]
        return list(reversed(rows[-max(1, limit) :]))

    def launch_batch_session(
        self,
        *,
        channel: str | None = None,
        gpu_key: str | None = None,
        gpu_preference: str = "auto_value",
        spot: bool = True,
        storage_mode: str = "ephemeral",
        max_session_usd: float = 5.0,
        max_session_minutes: int = 90,
        idle_timeout_sec: int = 120,
        container_disk_gb: int = 80,
        network_volume_id: str = "",
        worker_image: str = "",
        r2_env: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        if self.api_client is None:
            raise ValueError("RUNPOD_API_KEY is not configured for this channel or .env.")
        jobs = self.mailbox.list_pending_jobs()
        if not jobs:
            raise ValueError("No pending jobs in the RunPod queue.")
        chosen = pick_gpu_candidate(gpu_key or gpu_preference, prefer_spot=spot)
        plan = build_batch_plan(
            jobs,
            gpu_key=str(chosen["key"]),
            spot=spot,
            storage_mode=storage_mode,
            max_session_usd=max_session_usd,
        )
        if not plan.within_cap:
            raise ValueError(
                f"Projected ${plan.estimated_usd:.2f} exceeds max_session_usd ${plan.max_session_usd:.2f}"
            )
        prof = load_runpod_profiles()
        img_override = (worker_image or os.getenv("CLAWUPLOAD_RUNPOD_WORKER_IMAGE", "")).strip()
        if not img_override:
            try:
                from core.state import state as _st

                img_override = str(_st.get("runpod.worker_image") or "").strip()
            except Exception:
                img_override = ""
        resolved_image = img_override or str(
            prof.get("default_image") or "runpod/pytorch:2.4.0-py3.11-cuda12.4.1-devel-ubuntu22.04"
        )
        pod_env: dict[str, str] = {
            "RUNPOD_STORAGE_MODE": storage_mode,
            "RUNPOD_MAX_SESSION_USD": str(max_session_usd),
            "RUNPOD_MAX_SESSION_MINUTES": str(max_session_minutes),
            "RUNPOD_IDLE_TIMEOUT_SEC": str(idle_timeout_sec),
            "RUNPOD_HOURLY_USD": str(plan.hourly_usd),
            "RUNPOD_API_KEY": self.api_client.api_key,
        }
        for k, v in (r2_env or {}).items():
            if v:
                pod_env[k] = v

        spec = PodSpec(
            name=f"clawupload-{(channel or 'studio').lower()}-{int(datetime.now(timezone.utc).timestamp())}",
            image=resolved_image,
            gpu_id=str(chosen.get("runpod_id") or "NVIDIA L40S"),
            storage_mode=storage_mode,
            container_disk_gb=container_disk_gb,
            volume_in_gb=0,
            network_volume_id=network_volume_id,
            spot=spot,
            env=pod_env,
        )
        created = self.api_client.create_pod(spec)
        pod_id = str(created.get("id") or "")
        if not pod_id:
            raise RuntimeError("RunPod create_pod returned no pod id")
        rec = self.record_session(
            pod_id=pod_id,
            channel=channel,
            gpu_key=str(chosen["key"]),
            hourly_usd=plan.hourly_usd,
            max_session_usd=max_session_usd,
            max_session_minutes=max_session_minutes,
            storage_mode=storage_mode,
        )
        return {"session": rec, "plan": plan.to_dict()}

    def _finish_session(self, pod_id: str, reason: str) -> None:
        with self._lock:
            for s in self._sessions:
                if s.get("pod_id") == pod_id and s.get("status") == "running":
                    elapsed = _elapsed_minutes(str(s.get("started_at") or ""))
                    s["status"] = "terminated"
                    s["ended_at"] = _now_iso()
                    s["end_reason"] = reason
                    s["estimated_usd"] = round((elapsed / 60.0) * float(s.get("hourly_usd") or 0.0), 4)
            self._persist()

    def check_and_enforce(self) -> list[dict[str, Any]]:
        """Terminate any active pod exceeding max_session_minutes or max_session_usd."""
        if self.api_client is None:
            return []
        actions: list[dict[str, Any]] = []
        for s in self.active_sessions():
            pod_id = str(s["pod_id"])
            reason: str | None = None
            if float(s["elapsed_minutes"]) >= float(s["max_session_minutes"]):
                reason = "max_session_minutes"
            elif float(s["estimated_usd"]) >= float(s["max_session_usd"]):
                reason = "max_session_usd"
            if reason:
                self.api_client.terminate_pod(pod_id)
                self._finish_session(pod_id, reason)
                actions.append({"pod_id": pod_id, "reason": reason})
        return actions

    def emergency_stop_all(self) -> list[str]:
        """Terminate every active tracked pod immediately ($0/hr, $0/mo)."""
        stopped: list[str] = []
        for s in self.active_sessions():
            pod_id = str(s["pod_id"])
            if self.api_client is not None:
                self.api_client.terminate_pod(pod_id)
            self._finish_session(pod_id, "manual_emergency_stop")
            stopped.append(pod_id)
        return stopped


def build_default_watchdog(channel: str | None = None) -> RunPodWatchdog:
    from core.state import state
    from services.storage.channel_credentials import resolve_r2_config, resolve_runpod_api_key

    rp_key = resolve_runpod_api_key(channel)
    r2_cfg = resolve_r2_config(channel)
    api = RunPodApiClient(rp_key) if rp_key else None
    sync_dir = str(state.get("runpod.r2_sync_dir") or "compute_hub")
    mb = build_mailbox(local_dir=sync_dir, r2_config=r2_cfg)
    return RunPodWatchdog(api_client=api, mailbox=mb)
