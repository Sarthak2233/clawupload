from __future__ import annotations

import threading
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


@dataclass
class RunRecord:
    run_id: str
    pipeline: str
    status: str  # queued | running | completed | failed
    stage: str = "init"
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    result: dict[str, Any] = field(default_factory=dict)
    error: str | None = None


_lock = threading.Lock()
_runs: dict[str, RunRecord] = {}


def create_run(pipeline: str) -> RunRecord:
    rid = str(uuid.uuid4())
    rec = RunRecord(run_id=rid, pipeline=pipeline, status="queued")
    with _lock:
        _runs[rid] = rec
    return rec


def get_run(run_id: str) -> RunRecord | None:
    with _lock:
        return _runs.get(run_id)


def update_run(run_id: str, **kwargs: Any) -> RunRecord | None:
    with _lock:
        rec = _runs.get(run_id)
        if not rec:
            return None
        for k, v in kwargs.items():
            if hasattr(rec, k):
                setattr(rec, k, v)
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
    }