from __future__ import annotations

from typing import Any


def review_shot_plan(shot_list: dict) -> dict[str, Any]:
    """Light inferential hints (rule-based until vision model wired)."""
    hints: list[dict[str, str]] = []
    for shot in shot_list.get("scenes") or []:
        idx = shot.get("index")
        movement = (shot.get("camera_movement") or "").strip()
        if not movement:
            hints.append(
                {
                    "shot_index": str(idx),
                    "hint": "Consider adding camera_movement for cinematic pacing",
                }
            )
    return {"status": "advisory", "hints": hints}