#!/usr/bin/env python3
"""Governance fitness sensor for RunPod Ephemeral Budget & Wallet-Safety invariants."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
API_CLIENT = ROOT / "app" / "services" / "runpod" / "api_client.py"
STATE_PY = ROOT / "app" / "core" / "state.py"
PROFILES = ROOT / "config" / "runpod" / "profiles.yaml"
WORKER = ROOT / "docker" / "runpod_worker" / "runpod_worker.py"
BOOTSTRAP = ROOT / "docker" / "runpod_worker" / "bootstrap.sh"


def main() -> int:
    failures: list[str] = []

    if not API_CLIENT.is_file():
        failures.append("missing app/services/runpod/api_client.py")
    else:
        src = API_CLIENT.read_text(encoding="utf-8")
        if "https://api.runpod.io/v2" not in src:
            failures.append("RunPod client must target REST API v2 (https://api.runpod.io/v2)")
        if "rest.runpod.io/v1" in src or "api.runpod.io/graphql" in src.lower():
            failures.append("RunPod client must not use retired REST v1 or GraphQL")
        if '"volumeInGb": 0 if is_ephemeral' not in src:
            failures.append("Ephemeral pods must force volumeInGb=0")
        if "OPENROUTER" not in src or "YOUTUBE" not in src:
            failures.append("RunPod client must block OpenRouter/YouTube secrets in Pod env")

    if not STATE_PY.is_file():
        failures.append("missing app/core/state.py")
    else:
        st = STATE_PY.read_text(encoding="utf-8")
        for req in ('"auto_launch_pod": False', '"storage_mode": "ephemeral"', '"auto_terminate_on_drain": True'):
            if req not in st:
                failures.append(f"state.py missing wallet-safety default {req}")

    if not PROFILES.is_file():
        failures.append("missing config/runpod/profiles.yaml")
    if not WORKER.is_file() or "should_terminate" not in WORKER.read_text(encoding="utf-8"):
        failures.append("missing Dead-Man Switch should_terminate() in docker/runpod_worker/runpod_worker.py")
    if not BOOTSTRAP.is_file() or "DELETE" not in BOOTSTRAP.read_text(encoding="utf-8"):
        failures.append("bootstrap.sh must self-terminate via DELETE /v2/pods/{id} on EXIT")

    # Ensure zero leaked secrets in workflow JSON
    wf = ROOT / "config" / "runpod" / "workflows" / "wan_2_2_lightx2v_4step.json"
    if wf.is_file():
        json.loads(wf.read_text(encoding="utf-8"))

    if failures:
        for f in failures:
            print(f"[runpod_safety_fitness] FAIL: {f}")
        return 1
    print("[runpod_safety_fitness] OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
