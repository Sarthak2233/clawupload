"""Lightweight storage helpers shared across pipelines."""

import os
from datetime import datetime, timezone


def _default_output_dir() -> str:
    if os.path.isdir("/app"):
        return "/app/output"
    this_dir = os.path.dirname(os.path.abspath(__file__))
    return os.path.abspath(os.path.join(this_dir, "..", "..", "..", "output"))


def ensure_storage_paths(output_dir: str | None = None) -> str:
    """Ensure output directory exists; return its path."""
    base = output_dir or _default_output_dir()
    os.makedirs(base, exist_ok=True)
    return base


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()
