from __future__ import annotations

from services.cinema.duration_budgeter import DurationBudget


def build_shot_list(budget: DurationBudget, beat_sheet: dict) -> dict:
    """Director/editor pass: one medium shot per beat sheet scene (M3 MVP)."""
    beats = beat_sheet.get("scenes")
    if beats:
        scenes: list[dict] = []
        for item in beats:
            scenes.append(
                {
                    "index": item.get("index", len(scenes)),
                    "shot_type": item.get("shot_type") or "medium",
                    "camera_movement": item.get("camera_movement") or "static",
                    "lighting": item.get("lighting") or "",
                    "transition": item.get("transition") or "cut",
                    "focus_character": item.get("focus_character"),
                    "location_id": item.get("location_id"),
                    "characters": beat_sheet.get("characters", []),
                    "reuse": None,
                    "flashback": None,
                    "media": "video",
                }
            )
        return {"scenes": scenes}
    scenes = []
    for i in range(budget.scene_count):
        scenes.append(
            {
                "index": i,
                "shot_type": "medium",
                "transition": "cut",
                "characters": beat_sheet.get("characters", []),
                "reuse": None,
                "flashback": None,
                "media": "video",
            }
        )
    return {"scenes": scenes}