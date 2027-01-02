from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal

HubResultStatus = Literal["hit", "failed", "offline", "timeout", "unsupported", "deferred_t4"]


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class HubHeartbeat:
    online: bool
    state: str = "offline"
    gpu: str | None = None
    profile: str | None = None
    accelerator: str | None = None
    vram_gb: float | None = None
    capabilities: list[str] = field(default_factory=list)
    engines: dict[str, str] = field(default_factory=dict)
    pending: int = 0
    current_job: str | None = None
    updated_at: str | None = None
    age_sec: float | None = None


@dataclass
class HubJob:
    job_id: str
    project: str
    task_type: str
    inputs: dict[str, Any] = field(default_factory=dict)
    preferred_gpu_tier: str = "T4_light"
    asset_files: list[str] = field(default_factory=list)
    created_at: str = field(default_factory=utc_now_iso)

    def filename(self) -> str:
        safe_proj = "".join(c for c in self.project if c.isalnum() or c in ("_", "-")).lower() or "app"
        safe_id = "".join(c for c in self.job_id if c.isalnum() or c in ("_", "-"))
        return f"{safe_proj}_{safe_id}.json"

    def output_rel_dir(self) -> str:
        return f"outputs/{self.project}/{self.job_id}"

    def input_rel_dir(self) -> str:
        return f"inputs/{self.project}/{self.job_id}"

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "job_id": self.job_id,
            "project": self.project,
            "task_type": self.task_type,
            "preferred_gpu_tier": self.preferred_gpu_tier,
            "created_at": self.created_at,
            "inputs": self.inputs,
            "output_prefix": self.output_rel_dir(),
        }
        if self.asset_files:
            payload["asset_files"] = list(self.asset_files)
        return payload


@dataclass
class HubResult:
    status: HubResultStatus
    job_id: str
    paths: list[Path] = field(default_factory=list)
    error: str | None = None
