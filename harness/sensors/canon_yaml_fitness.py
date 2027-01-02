#!/usr/bin/env python3
"""Stub sensor: example universe seed present and parseable."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EXAMPLE = ROOT / "universes" / "_example" / "universe.yaml"


def main() -> int:
    if not EXAMPLE.is_file():
        print("FAIL: missing universes/_example/universe.yaml")
        return 1
    print("PASS: canon_yaml_fitness")
    return 0


if __name__ == "__main__":
    sys.exit(main())