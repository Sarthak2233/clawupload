"""TDD tests for RunPod in-pod worker Dead-Man Switch triggers."""

from __future__ import annotations

import importlib.util
from pathlib import Path

_WORKER_PATH = Path(__file__).resolve().parents[2] / "docker" / "runpod_worker" / "runpod_worker.py"


def _load_worker():
    spec = importlib.util.spec_from_file_location("runpod_worker", _WORKER_PATH)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_deadman_switch_triggers():
    mod = _load_worker()
    assert mod.should_terminate(elapsed_sec=10, idle_sec=125, estimated_usd=0.1, max_session_minutes=90, idle_timeout_sec=120, max_session_usd=5.0) == "idle_timeout"
    assert mod.should_terminate(elapsed_sec=5401, idle_sec=0, estimated_usd=0.5, max_session_minutes=90, idle_timeout_sec=120, max_session_usd=5.0) == "max_session_minutes"
    assert mod.should_terminate(elapsed_sec=60, idle_sec=0, estimated_usd=5.05, max_session_minutes=90, idle_timeout_sec=120, max_session_usd=5.0) == "max_session_usd"
    assert mod.should_terminate(elapsed_sec=60, idle_sec=5, estimated_usd=0.2, max_session_minutes=90, idle_timeout_sec=120, max_session_usd=5.0) is None
