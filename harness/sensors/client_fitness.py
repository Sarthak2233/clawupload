#!/usr/bin/env python3
"""Control plane UI invariant: client/ Vite React PWA scaffold and screens."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PHASES = ROOT / "harness" / "state" / "phases.json"
CLIENT = ROOT / "client"
REQUIRED = (
    CLIENT / "package.json",
    CLIENT / "vite.config.ts",
    CLIENT / "src" / "api" / "client.ts",
    CLIENT / "src" / "components" / "AppShell.tsx",
    CLIENT / "src" / "screens" / "StatusScreen.tsx",
    CLIENT / "src" / "screens" / "SettingsScreen.tsx",
    CLIENT / "src" / "screens" / "InfraScreen.tsx",
    CLIENT / "src" / "screens" / "CinemaScreen.tsx",
    CLIENT / "src" / "styles" / "tokens.css",
)


def main() -> int:
    failures: list[str] = []
    for path in REQUIRED:
        if not path.is_file():
            failures.append(f"missing {path.relative_to(ROOT)}")
    pkg = CLIENT / "package.json"
    if pkg.is_file():
        data = json.loads(pkg.read_text(encoding="utf-8"))
        deps = {**data.get("dependencies", {}), **data.get("devDependencies", {})}
        if "vite" not in deps or "react" not in deps:
            failures.append("client/package.json must list vite and react")
    if PHASES.is_file():
        inv = (json.loads(PHASES.read_text(encoding="utf-8")).get("product_invariants") or {}).get(
            "control_plane_ui"
        )
        if not inv or inv.get("client_stack") != "vite_react_pwa":
            failures.append("phases.json control_plane_ui.client_stack must be vite_react_pwa")
        if inv and inv.get("client_path") != "client/":
            failures.append("phases.json control_plane_ui.client_path must be client/")
    if failures:
        for f in failures:
            print(f"[client_fitness] FAIL: {f}")
        return 1
    print("[client_fitness] OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())