#!/usr/bin/env python3
"""Assert episode_standards and cinema beat prompt act structure are present."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PHASES = ROOT / "harness" / "state" / "phases.json"
PROMPTS = ROOT / "app" / "configs" / "prompts.yaml"


def main() -> int:
    failures: list[str] = []
    if not PHASES.is_file():
        failures.append("missing phases.json")
    else:
        data = json.loads(PHASES.read_text(encoding="utf-8"))
        inv = data.get("product_invariants") or {}
        ep = inv.get("episode_standards") or {}
        for profile in ("movie_16x9", "movie_9x16"):
            if profile not in ep:
                failures.append(f"episode_standards missing {profile}")
        m6 = next((p for p in data.get("phases", []) if p.get("id") == "M6"), None)
        if not m6:
            failures.append("phases.json missing M6 production harness phase")

    if not PROMPTS.is_file():
        failures.append("missing prompts.yaml")
    else:
        text = PROMPTS.read_text(encoding="utf-8")
        if "cinema_beat_sheet" not in text or "acts" not in text:
            failures.append("cinema_beat_sheet prompt missing act structure")
        if "cinema_cinematography" not in text:
            failures.append("cinema_cinematography prompt missing")

    if failures:
        for f in failures:
            print(f"episode_standards_fitness: {f}", file=sys.stderr)
        return 1
    print("episode_standards_fitness: ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())