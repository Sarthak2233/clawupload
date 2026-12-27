#!/usr/bin/env python3
"""VCE pairing governance: resolver module, capability registry, pairing doc."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PHASES = ROOT / "harness" / "state" / "phases.json"
RESOLVER = ROOT / "app" / "services" / "production_harness" / "capability_resolver.py"
CAPS = ROOT / "app" / "configs" / "model_capabilities.yaml"
PAIRING_DOC = ROOT / "harness" / "state" / "CAPABILITY_PAIRING.md"
DIRECTOR = ROOT / "app" / "services" / "production_harness" / "director.py"
CONTROL_API = ROOT / "app" / "control_api" / "main.py"


def main() -> int:
    failures: list[str] = []
    for path, label in (
        (RESOLVER, "capability_resolver"),
        (CAPS, "model_capabilities.yaml"),
        (PAIRING_DOC, "CAPABILITY_PAIRING.md"),
    ):
        if not path.is_file():
            failures.append(f"missing {label}")
    if PHASES.is_file():
        data = json.loads(PHASES.read_text(encoding="utf-8"))
        inv = (data.get("product_invariants") or {}).get("visual_continuity")
        if not inv:
            failures.append("phases.json missing product_invariants.visual_continuity")
        elif inv.get("pairing_policy") != "warn_and_block_render":
            failures.append("visual_continuity.pairing_policy must be warn_and_block_render")
    else:
        failures.append("missing phases.json")
    if not DIRECTOR.is_file():
        failures.append("missing ProductionDirector (director.py)")
    if not CONTROL_API.is_file() or "/v1/studio/capabilities" not in CONTROL_API.read_text(encoding="utf-8"):
        failures.append("control_api missing GET /v1/studio/capabilities")
    if failures:
        for f in failures:
            print(f"[pairing_fitness] FAIL: {f}")
        return 1
    print("[pairing_fitness] OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())