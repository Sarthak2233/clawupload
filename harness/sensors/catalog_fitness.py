#!/usr/bin/env python3
"""Verify studio catalog migrations, public api module, and no legacy shim imports."""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MIGRATIONS = ROOT / "app" / "services" / "studio_catalog" / "migrations"
AGENTS = ROOT / "AGENTS.md"
API_MODULE = ROOT / "app" / "services" / "studio_catalog" / "api.py"
APP_DIR = ROOT / "app"

BANNED_IMPORT_PATTERNS = (
    re.compile(r"\bservices\.publish_reuse\b"),
    re.compile(r"\bservices\.cinema_catalog\b"),
    re.compile(r"\bservices\.cinema_reuse\b"),
)
BANNED_CATALOG_SYMBOLS = (
    re.compile(r"\bcross_vertical_blob_use\b"),
    re.compile(r"\bCrossVerticalBlobUse\b"),
    re.compile(r"\.cross_vertical\b"),
)
STUDIO_CATALOG_ROOT = ROOT / "app" / "services" / "studio_catalog"


def main() -> int:
    failures: list[str] = []
    if not MIGRATIONS.is_dir():
        failures.append("missing studio_catalog migrations directory")
    elif not list(MIGRATIONS.glob("*.sql")):
        failures.append("no studio_catalog SQL migrations")
    if not API_MODULE.is_file():
        failures.append("missing studio_catalog/api.py public module")
    if not AGENTS.is_file() or "1.1 Cinema" not in AGENTS.read_text(encoding="utf-8"):
        failures.append("AGENTS.md missing §1.1 cinema carve-out")

    for py in APP_DIR.rglob("*.py"):
        rel = py.relative_to(ROOT)
        if "studio_catalog" in py.parts:
            continue
        text = py.read_text(encoding="utf-8", errors="ignore")
        for pat in BANNED_IMPORT_PATTERNS:
            if pat.search(text):
                failures.append(f"legacy catalog import in {rel} (use services.studio_catalog.api)")
                break

    for name in ("publish_reuse", "cinema_catalog", "cinema_reuse"):
        if (ROOT / "app" / "services" / name).exists():
            failures.append(f"shim package still present: app/services/{name}")

    for py in STUDIO_CATALOG_ROOT.rglob("*.py"):
        rel = py.relative_to(ROOT)
        text = py.read_text(encoding="utf-8", errors="ignore")
        for pat in BANNED_CATALOG_SYMBOLS:
            if pat.search(text):
                failures.append(f"legacy cross_vertical symbol in {rel}")
                break

    for name in ("movie_pipeline.py",):
        mp = ROOT / "app" / "pipelines" / name
        if mp.is_file() and "flashback" in mp.read_text(encoding="utf-8"):
            failures.append(f"{name} must not import cinema flashback bridge (cinema_only)")

    if failures:
        for f in failures:
            print(f"FAIL: {f}")
        return 1
    print("PASS: catalog_fitness")
    return 0


if __name__ == "__main__":
    sys.exit(main())