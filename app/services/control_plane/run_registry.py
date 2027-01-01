from __future__ import annotations

import json
import os
import threading
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def factory_now() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class RunRecord:
    run_id: str
    pipeline: str
    status: str  # queued | running | completed | failed
    stage: str = "init"
    created_at: str = field(default_factory=factory_now)
    result: dict[str, Any] = field(default_factory=dict)
    error: str | None = None
    channel: str | None = None


_lock = threading.Lock()
_runs: dict[str, RunRecord] = {}
_loaded_path: str | None = None


def _store_path() -> Path:
    override = os.getenv("CLAWUPLOAD_CONTROL_RUNS_PATH", "").strip()
    if override:
        return Path(override)
    return Path("output") / "control_runs.json"


def _persist() -> None:
    path = _store_path()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = {rid: asdict(rec) for rid, rec in _runs.items()}
        tmp_path = path.with_name(f".{path.name}.{os.getpid()}.{uuid.uuid4().hex[:6]}.tmp")
        tmp_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        os.replace(tmp_path, path)
    except OSError:
        # Read-only or root-owned output dir must not crash status polling.
        return


def _load() -> None:
    global _loaded_path
    path = _store_path()
    path_str = str(path)
    if _loaded_path != path_str:
        _runs.clear()
        _loaded_path = path_str
    if not path.is_file() or _runs:
        return
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, ValueError):
        return
    for rid, item in raw.items():
        _runs[rid] = RunRecord(
            run_id=item.get("run_id", rid),
            pipeline=item.get("pipeline", "shorts"),
            status=item.get("status", "queued"),
            stage=item.get("stage", "init"),
            created_at=item.get("created_at") or factory_now(),
            result=item.get("result") or {},
            error=item.get("error"),
            channel=item.get("channel"),
        )


def create_run(pipeline: str, *, channel: str | None = None) -> RunRecord:
    rid = str(uuid.uuid4())
    rec = RunRecord(run_id=rid, pipeline=pipeline, status="queued", channel=channel)
    with _lock:
        _load()
        _runs[rid] = rec
        _persist()
    return rec


def get_run(run_id: str) -> RunRecord | None:
    with _lock:
        _load()
        return _runs.get(run_id)


def list_runs() -> list[RunRecord]:
    with _lock:
        _load()
        return sorted(_runs.values(), key=lambda r: r.created_at, reverse=True)


def update_run(run_id: str, **kwargs: Any) -> RunRecord | None:
    with _lock:
        _load()
        rec = _runs.get(run_id)
        if not rec:
            return None
        for k, v in kwargs.items():
            if hasattr(rec, k):
                setattr(rec, k, v)
        _persist()
        return rec


def run_to_dict(rec: RunRecord) -> dict[str, Any]:
    return {
        "run_id": rec.run_id,
        "pipeline": rec.pipeline,
        "status": rec.status,
        "stage": rec.stage,
        "created_at": rec.created_at,
        "result": rec.result,
        "error": rec.error,
        "channel": rec.channel,
    }
