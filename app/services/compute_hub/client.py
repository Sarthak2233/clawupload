"""Atomic mailbox client for the zero-tunnel Google Colab Compute Hub.

Communication happens strictly via files inside a shared folder (e.g., Google Drive
``MyDrive/ai-compute-hub/`` synced via ``rclone`` to ``./compute_hub`` on a VPS).
No HTTP tunnels or public proxies are used.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from core.logger import get_logger
from services.compute_hub.models import HubHeartbeat, HubJob, HubResult

logger = get_logger(__name__)

_SECRET_KEY_PATTERN = re.compile(
    r"(API_KEY|ACCESS_TOKEN|REFRESH_TOKEN|CLIENT_SECRET|BEARER_TOKEN|PRIVATE_KEY|PASSWORD|SECRET)",
    re.IGNORECASE,
)

_REPO_ROOT = Path(__file__).resolve().parents[3]
_ALLOWED_STAGE_ROOTS: tuple[Path, ...] = (
    _REPO_ROOT / "universes",
    _REPO_ROOT / "voices",
    _REPO_ROOT / "output",
    _REPO_ROOT / "temp",
    _REPO_ROOT / "assets",
)

TPU_ALLOWED_TASKS = frozenset({"llm_batch", "hello_gpu", "python_script"})
_TASK_ALIASES: dict[str, tuple[str, ...]] = {
    "tts_batch": ("tts_batch", "xtts_batch"),
    "xtts_batch": ("xtts_batch", "tts_batch"),
    "tts_voice_design": ("tts_voice_design", "tts_batch"),
}
_TASK_ROUTE_MAP: dict[str, tuple[str, str]] = {
    "llm_batch": ("COLAB_HUB_ROUTE_LLM", "compute_hub.route.llm"),
    "comfy_still": ("COLAB_HUB_ROUTE_IMAGE", "compute_hub.route.image"),
    "comfy_clip": ("COLAB_HUB_ROUTE_VIDEO", "compute_hub.route.video"),
    "tts_batch": ("COLAB_HUB_ROUTE_VOICE", "compute_hub.route.voice"),
    "xtts_batch": ("COLAB_HUB_ROUTE_VOICE", "compute_hub.route.voice"),
    "tts_voice_design": ("COLAB_HUB_ROUTE_VOICE", "compute_hub.route.voice"),
    "whisper_transcribe": ("COLAB_HUB_ROUTE_TRANSCRIBE", "compute_hub.route.transcribe"),
    "musetalk_lipsync": ("COLAB_HUB_ROUTE_LIPSYNC", "compute_hub.route.lipsync"),
}


class SecretInManifestError(ValueError):
    """Raised when a caller attempts to place secret material into a Drive job manifest."""


def _get_state() -> Any:
    try:
        from core.state import state

        return state
    except Exception:
        return None


def _env_or_state(env_key: str, state_key: str, default: Any) -> Any:
    raw_env = os.getenv(env_key)
    if raw_env is not None and raw_env.strip() != "":
        return raw_env.strip()
    st = _get_state()
    if st is not None:
        val = st.get(state_key, None)
        if val is not None and (not isinstance(val, str) or val.strip() != ""):
            return val
    return default


def _to_bool(val: Any, default: bool = True) -> bool:
    if isinstance(val, bool):
        return val
    if val is None:
        return default
    text = str(val).strip().lower()
    if text in ("0", "false", "no", "off"):
        return False
    if text in ("1", "true", "yes", "on"):
        return True
    return default


def _to_int(val: Any, default: int) -> int:
    try:
        return int(val)
    except (TypeError, ValueError):
        return default


def _to_float(val: Any, default: float) -> float:
    try:
        return float(val)
    except (TypeError, ValueError):
        return default


def default_hub_dir() -> Path:
    return Path(str(_env_or_state("COLAB_HUB_DIR", "compute_hub.hub_dir", "compute_hub")))


def hub_enabled() -> bool:
    return _to_bool(_env_or_state("COLAB_HUB_ENABLED", "compute_hub.enabled", True), True)


def skip_local_ai() -> bool:
    return _to_bool(_env_or_state("COLAB_HUB_SKIP_LOCAL_AI", "compute_hub.skip_local_ai", True), True)


def failover_to_openrouter() -> bool:
    return _to_bool(
        _env_or_state("COLAB_HUB_FAILOVER_TO_OPENROUTER", "compute_hub.failover_to_openrouter", True),
        True,
    )


def budget_mode() -> str:
    mode = str(_env_or_state("COLAB_HUB_BUDGET_MODE", "compute_hub.budget_mode", "auto")).strip().lower()
    return mode if mode in ("auto", "free", "pro") else "auto"


def tpu_media_policy() -> str:
    policy = str(
        _env_or_state("COLAB_HUB_TPU_MEDIA_POLICY", "compute_hub.tpu_media_policy", "openrouter")
    ).strip().lower()
    return policy if policy in ("defer_to_t4", "openrouter") else "openrouter"


def tts_engine() -> str:
    engine = str(_env_or_state("COLAB_HUB_TTS_ENGINE", "compute_hub.tts_engine", "qwen3_tts")).strip().lower()
    return engine if engine in ("qwen3_tts", "kokoro", "zonos", "xtts_v2") else "qwen3_tts"


def allow_free_t4_clips() -> bool:
    return _to_bool(_env_or_state("COLAB_HUB_ALLOW_FREE_T4_CLIPS", "compute_hub.allow_free_t4_clips", False), False)


def route_flags() -> dict[str, bool]:
    return {
        "llm": _to_bool(_env_or_state("COLAB_HUB_ROUTE_LLM", "compute_hub.route.llm", True), True),
        "image": _to_bool(_env_or_state("COLAB_HUB_ROUTE_IMAGE", "compute_hub.route.image", True), True),
        "video": _to_bool(_env_or_state("COLAB_HUB_ROUTE_VIDEO", "compute_hub.route.video", True), True),
        "voice": _to_bool(_env_or_state("COLAB_HUB_ROUTE_VOICE", "compute_hub.route.voice", True), True),
        "transcribe": _to_bool(
            _env_or_state("COLAB_HUB_ROUTE_TRANSCRIBE", "compute_hub.route.transcribe", True),
            True,
        ),
        "lipsync": _to_bool(
            _env_or_state("COLAB_HUB_ROUTE_LIPSYNC", "compute_hub.route.lipsync", True),
            True,
        ),
    }


def should_route_to_hub(task_type: str) -> bool:
    """Return True iff Colab Hub is globally enabled AND this task's route toggle is enabled."""
    if not hub_enabled():
        return False
    mapping = _TASK_ROUTE_MAP.get(task_type)
    if mapping is None:
        return True
    env_key, state_key = mapping
    return _to_bool(_env_or_state(env_key, state_key, True), True)


def _parse_iso(raw: str | None) -> datetime | None:
    if not raw:
        return None
    text = str(raw).strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(text)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _assert_no_secrets(obj: Any, *, prefix: str = "") -> None:
    if isinstance(obj, dict):
        for k, v in obj.items():
            key_str = str(k)
            if _SECRET_KEY_PATTERN.search(key_str):
                raise SecretInManifestError(
                    f"Refusing to write potential secret key '{prefix}{key_str}' into compute hub manifest."
                )
            _assert_no_secrets(v, prefix=f"{prefix}{key_str}.")
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            _assert_no_secrets(item, prefix=f"{prefix}[{idx}].")


def _atomic_write_json(target: Path, payload: dict[str, Any]) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".hub_", suffix=".tmp", dir=str(target.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_name, target)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def _sanitize_dest_name(dest_name: str) -> str:
    clean = dest_name.strip()
    if not clean or "/" in clean or "\\" in clean or ".." in clean or clean.startswith("."):
        raise ValueError(f"Invalid staged asset filename: {dest_name!r}")
    return clean


def _is_under_allowed_roots(path: Path) -> bool:
    resolved = path.resolve()
    for root in _ALLOWED_STAGE_ROOTS:
        try:
            resolved.relative_to(root.resolve())
            return True
        except ValueError:
            continue
    return False


def heartbeat_supports_task(hb: HubHeartbeat, task_type: str) -> tuple[bool, str | None]:
    """Check whether the live Colab runtime and budget policy permit running task_type."""
    if hb.profile == "free_tpu_v5e1" or hb.accelerator == "tpu":
        if task_type not in TPU_ALLOWED_TASKS:
            return False, "tpu_cannot_run_task"
        return True, None
    if hb.capabilities:
        accepted = _TASK_ALIASES.get(task_type, (task_type,))
        if not any(cap in hb.capabilities for cap in accepted):
            return False, f"runtime_missing_capability:{task_type}"
    if task_type == "comfy_clip" and (budget_mode() == "free" or hb.profile == "free_t4"):
        if not allow_free_t4_clips():
            return False, "free_t4_clips_disabled"
    return True, None


class ComputeHubClient:
    def __init__(
        self,
        hub_dir: Path | str | None = None,
        *,
        heartbeat_stale_sec: int | None = None,
    ) -> None:
        self.hub_dir = Path(hub_dir) if hub_dir is not None else default_hub_dir()
        if heartbeat_stale_sec is not None:
            self.heartbeat_stale_sec = int(heartbeat_stale_sec)
        else:
            self.heartbeat_stale_sec = _to_int(
                _env_or_state("COLAB_HUB_HEARTBEAT_STALE_SEC", "compute_hub.heartbeat_stale_sec", 180),
                180,
            )

    @property
    def pending_dir(self) -> Path:
        return self.hub_dir / "jobs" / "pending"

    @property
    def running_dir(self) -> Path:
        return self.hub_dir / "jobs" / "running"

    @property
    def done_dir(self) -> Path:
        return self.hub_dir / "jobs" / "done"

    @property
    def failed_dir(self) -> Path:
        return self.hub_dir / "jobs" / "failed"

    @property
    def inputs_dir(self) -> Path:
        return self.hub_dir / "inputs"

    @property
    def heartbeat_path(self) -> Path:
        return self.hub_dir / "heartbeat.json"

    @property
    def stop_sentinel_path(self) -> Path:
        return self.hub_dir / "STOP"

    def ensure_dirs(self) -> None:
        for d in (
            self.pending_dir,
            self.running_dir,
            self.done_dir,
            self.failed_dir,
            self.inputs_dir,
            self.hub_dir / "outputs",
        ):
            d.mkdir(parents=True, exist_ok=True)

    def is_dir_writable(self) -> bool:
        target = self.hub_dir
        while not target.exists():
            parent = target.parent
            if parent == target:
                return False
            target = parent
        return os.access(target, os.W_OK | os.X_OK)

    def read_heartbeat(self, now_utc: datetime | None = None) -> HubHeartbeat:
        if not self.heartbeat_path.is_file():
            return HubHeartbeat(online=False, state="offline")
        try:
            data = json.loads(self.heartbeat_path.read_text(encoding="utf-8"))
        except Exception:
            return HubHeartbeat(online=False, state="unreadable")
        updated = _parse_iso(data.get("updated_at"))
        if not updated:
            return HubHeartbeat(online=False, state="offline")
        now = now_utc or datetime.now(timezone.utc)
        age = max(0.0, (now - updated).total_seconds())
        online = age <= self.heartbeat_stale_sec
        raw_caps = data.get("capabilities")
        caps = [str(c) for c in raw_caps] if isinstance(raw_caps, list) else []
        raw_engines = data.get("engines")
        engines = {str(k): str(v) for k, v in raw_engines.items()} if isinstance(raw_engines, dict) else {}
        vram_raw = data.get("vram_gb")
        vram_gb = float(vram_raw) if isinstance(vram_raw, (int, float)) else None
        return HubHeartbeat(
            online=online,
            state=str(data.get("state") or ("online" if online else "stale")),
            gpu=data.get("gpu"),
            profile=str(data["profile"]) if data.get("profile") else None,
            accelerator=str(data["accelerator"]) if data.get("accelerator") else None,
            vram_gb=vram_gb,
            capabilities=caps,
            engines=engines,
            pending=int(data.get("pending") or 0),
            current_job=data.get("current_job"),
            updated_at=updated.isoformat(),
            age_sec=round(age, 1),
        )

    def stage_input_file(self, job: HubJob, src_path: Path | str, dest_name: str) -> str:
        """Copy an asset file from an allowed root into compute_hub/inputs/<project>/<job_id>/."""
        clean_name = _sanitize_dest_name(dest_name)
        src = Path(src_path)
        if not src.is_file():
            raise FileNotFoundError(f"Asset to stage not found: {src}")
        if not _is_under_allowed_roots(src):
            raise ValueError(f"Refusing to stage file outside allowed asset roots: {src}")
        rel_path = f"{job.input_rel_dir()}/{clean_name}"
        dst = self.hub_dir / rel_path
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        if rel_path not in job.asset_files:
            job.asset_files.append(rel_path)
        return rel_path

    def submit_job(self, job: HubJob) -> Path:
        payload = job.to_dict()
        _assert_no_secrets(payload)
        self.ensure_dirs()
        target = self.pending_dir / job.filename()
        _atomic_write_json(target, payload)
        logger.info("Queued Colab hub job %s (%s -> %s)", job.job_id, job.task_type, target)
        return target

    def cancel_pending(self, job: HubJob) -> bool:
        """Remove job manifest strictly from jobs/pending/ (never touches jobs/running/)."""
        target = self.pending_dir / job.filename()
        if target.is_file():
            try:
                target.unlink()
                return True
            except OSError:
                return False
        return False

    def clear_pending(self) -> int:
        if not self.pending_dir.is_dir():
            return 0
        removed = 0
        for p in self.pending_dir.glob("*.json"):
            try:
                p.unlink()
                removed += 1
            except OSError:
                pass
        return removed

    def write_stop_sentinel(self) -> Path:
        self.hub_dir.mkdir(parents=True, exist_ok=True)
        self.stop_sentinel_path.write_text(datetime.now(timezone.utc).isoformat() + "\n", encoding="utf-8")
        return self.stop_sentinel_path

    def clear_stop_sentinel(self) -> bool:
        if self.stop_sentinel_path.exists():
            self.stop_sentinel_path.unlink()
            return True
        return False

    def check_outputs(self, job: HubJob) -> list[Path]:
        out_dir = self.hub_dir / job.output_rel_dir()
        if not out_dir.is_dir():
            return []
        return sorted(p for p in out_dir.iterdir() if p.is_file() and not p.name.startswith("."))

    def check_failed(self, job: HubJob) -> str | None:
        fail_file = self.failed_dir / job.filename()
        if not fail_file.is_file():
            return None
        try:
            data = json.loads(fail_file.read_text(encoding="utf-8"))
            return str(data.get("error") or "Colab worker reported job failure")
        except Exception:
            return "Colab worker reported job failure"

    def ingest_job(self, job_id: str, dest_dir: Path | str, *, project: str = "clawupload") -> list[Path]:
        out_dir = self.hub_dir / "outputs" / project / job_id
        if not out_dir.is_dir():
            return []
        dest = Path(dest_dir)
        dest.mkdir(parents=True, exist_ok=True)
        copied: list[Path] = []
        for src in sorted(out_dir.iterdir()):
            if src.is_file() and not src.name.startswith("."):
                dst = dest / src.name
                shutil.copy2(src, dst)
                copied.append(dst)
        return copied

    def request_and_wait(
        self,
        job: HubJob,
        *,
        wait_seconds: float | None = None,
        poll_interval: float = 2.0,
        enqueue_if_offline: bool = False,
        cancel_pending_on_timeout: bool = True,
    ) -> HubResult:
        """Return existing output hit, fail fast when offline/unsupported, or wait when live."""
        from services.observability.run_trace import emit_model_io, emit_route_decision

        existing = self.check_outputs(job)
        if existing:
            emit_route_decision(
                task_type=job.task_type,
                scene_index=None,
                chosen_backend="cache",
                reason="cache_hit",
                extra={"job_id": job.job_id},
            )
            return HubResult(status="hit", job_id=job.job_id, paths=existing)

        err = self.check_failed(job)
        if err is not None:
            emit_route_decision(
                task_type=job.task_type,
                scene_index=None,
                chosen_backend="openrouter",
                reason="hub_job_failed",
                extra={"job_id": job.job_id, "error": err[:200]},
            )
            return HubResult(status="failed", job_id=job.job_id, error=err)

        hb = self.read_heartbeat()
        if not hb.online:
            if enqueue_if_offline:
                target = self.pending_dir / job.filename()
                if not target.is_file() and not (self.running_dir / job.filename()).is_file():
                    self.submit_job(job)
            emit_route_decision(
                task_type=job.task_type,
                scene_index=None,
                chosen_backend="openrouter",
                reason="hub_offline",
                extra={"job_id": job.job_id},
            )
            logger.info("Colab Compute Hub offline (job=%s); failing over immediately.", job.job_id)
            return HubResult(status="offline", job_id=job.job_id)

        supported, reason = heartbeat_supports_task(hb, job.task_type)
        if not supported:
            if reason == "tpu_cannot_run_task" and tpu_media_policy() == "defer_to_t4":
                target = self.pending_dir / job.filename()
                if not target.is_file() and not (self.running_dir / job.filename()).is_file():
                    self.submit_job(job)
                emit_route_decision(
                    task_type=job.task_type,
                    scene_index=None,
                    chosen_backend="colab_hub",
                    reason="tpu_defer_to_t4",
                    extra={"job_id": job.job_id, "profile": hb.profile},
                )
                logger.info(
                    "Colab TPU runtime cannot run %s (job=%s); deferred to T4 queue.",
                    job.task_type,
                    job.job_id,
                )
                return HubResult(status="deferred_t4", job_id=job.job_id, error=reason)
            emit_route_decision(
                task_type=job.task_type,
                scene_index=None,
                chosen_backend="openrouter",
                reason=str(reason or "hub_unsupported"),
                extra={"job_id": job.job_id, "profile": hb.profile},
            )
            logger.info(
                "Colab runtime (%s) does not accept %s (job=%s, reason=%s); skipping queue.",
                hb.profile or hb.gpu,
                job.task_type,
                job.job_id,
                reason,
            )
            return HubResult(status="unsupported", job_id=job.job_id, error=reason)

        target = self.pending_dir / job.filename()
        if not target.is_file() and not (self.running_dir / job.filename()).is_file():
            self.submit_job(job)

        default_wait = 600.0 if job.task_type == "comfy_clip" else 180.0
        configured_wait = _env_or_state("COLAB_HUB_WAIT_SECONDS", "compute_hub.wait_seconds", default_wait)
        timeout = float(wait_seconds) if wait_seconds is not None else _to_float(configured_wait, default_wait)
        t0 = time.monotonic()
        deadline = t0 + max(0.0, timeout)

        while time.monotonic() <= deadline:
            outputs = self.check_outputs(job)
            if outputs:
                emit_route_decision(
                    task_type=job.task_type,
                    scene_index=None,
                    chosen_backend="colab_hub",
                    reason="hub_online",
                    extra={"job_id": job.job_id, "profile": hb.profile},
                )
                emit_model_io(
                    provider="colab_hub",
                    model=str(hb.profile or hb.gpu or "colab"),
                    prompt=str(job.inputs.get("prompt") or job.inputs.get("user_prompt") or job.inputs.get("text") or ""),
                    params={"task_type": job.task_type, "job_id": job.job_id},
                    response_preview=f"{len(outputs)} output file(s)",
                    output_path=str(outputs[0]),
                    latency_ms=(time.monotonic() - t0) * 1000.0,
                    estimated_usd=0.0,
                    status="ok",
                )
                return HubResult(status="hit", job_id=job.job_id, paths=outputs)
            err = self.check_failed(job)
            if err is not None:
                emit_model_io(
                    provider="colab_hub",
                    model=str(hb.profile or hb.gpu or "colab"),
                    params={"task_type": job.task_type, "job_id": job.job_id},
                    response_preview=err[:500],
                    latency_ms=(time.monotonic() - t0) * 1000.0,
                    estimated_usd=0.0,
                    status="error",
                    error_category="hub_failed",
                )
                return HubResult(status="failed", job_id=job.job_id, error=err)
            time.sleep(poll_interval)

        if cancel_pending_on_timeout:
            self.cancel_pending(job)
        emit_model_io(
            provider="colab_hub",
            model=str(hb.profile or hb.gpu or "colab"),
            params={"task_type": job.task_type, "job_id": job.job_id},
            response_preview=f"timeout after {timeout:.1f}s",
            latency_ms=(time.monotonic() - t0) * 1000.0,
            estimated_usd=0.0,
            status="timeout",
            error_category="timeout",
        )
        logger.warning("Colab Compute Hub timed out after %.1fs (job=%s).", timeout, job.job_id)
        return HubResult(status="timeout", job_id=job.job_id)

    def _count_json(self, folder: Path) -> int:
        if not folder.is_dir():
            return 0
        return sum(1 for p in folder.iterdir() if p.is_file() and p.suffix == ".json" and not p.name.startswith("."))

    def status_summary(self) -> dict[str, Any]:
        hb = self.read_heartbeat()
        return {
            "enabled": hub_enabled(),
            "skip_local_ai": skip_local_ai(),
            "failover_to_openrouter": failover_to_openrouter(),
            "budget_mode": budget_mode(),
            "tpu_media_policy": tpu_media_policy(),
            "tts_engine": tts_engine(),
            "allow_free_t4_clips": allow_free_t4_clips(),
            "routes": route_flags(),
            "hub_dir": str(self.hub_dir),
            "writable": self.is_dir_writable(),
            "stop_requested": self.stop_sentinel_path.is_file(),
            "online": hb.online,
            "state": hb.state,
            "gpu": hb.gpu,
            "profile": hb.profile,
            "accelerator": hb.accelerator,
            "vram_gb": hb.vram_gb,
            "capabilities": hb.capabilities,
            "engines": hb.engines,
            "current_job": hb.current_job,
            "updated_at": hb.updated_at,
            "age_sec": hb.age_sec,
            "heartbeat_stale_sec": self.heartbeat_stale_sec,
            "counts": {
                "pending": self._count_json(self.pending_dir),
                "running": self._count_json(self.running_dir),
                "done": self._count_json(self.done_dir),
                "failed": self._count_json(self.failed_dir),
            },
        }
