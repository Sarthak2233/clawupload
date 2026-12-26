from __future__ import annotations

import json
import os
from pathlib import Path


def memory_path(universe_id: str) -> Path:
    return Path("output") / "universes" / universe_id / "memory.json"


def read_memory(universe_id: str) -> dict:
    path = memory_path(universe_id)
    if not path.is_file():
        return {"events": [], "character_state": {}}
    return json.loads(path.read_text(encoding="utf-8"))