from __future__ import annotations

from typing import Any, Callable

from services.cinema.duration_budgeter import DurationBudget
from services.universe.schema import VisualLookBible

_COVERAGE_PATTERN = [
    ("WS", "eye_level", 24, "deep"),
    ("MCU", "eye_level", 50, "shallow"),
    ("CU", "eye_level", 85, "shallow"),
    ("OTS", "eye_level", 50, "shallow"),
    ("MS", "low", 35, "shallow"),
    ("INSERT", "high", 85, "shallow"),
]


def build_shot_list(budget: DurationBudget, beat_sheet: dict) -> dict:
    """Director/editor pass: one medium shot per beat sheet scene (backward-compatible MVP)."""
    beats = beat_sheet.get("scenes")
    if beats:
        scenes: list[dict] = []
        for item in beats:
            scenes.append(
                {
                    "index": item.get("index", len(scenes)),
                    "shot_type": item.get("shot_type") or "medium",
                    "shot_size": item.get("shot_size") or "MS",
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
                "shot_size": "MS",
                "transition": "cut",
                "characters": beat_sheet.get("characters", []),
                "reuse": None,
                "flashback": None,
                "media": "video",
            }
        )
    return {"scenes": scenes}


def expand_shots_with_dop(
    budget: DurationBudget,
    beat_sheet: dict[str, Any],
    *,
    visual_look: VisualLookBible | None = None,
    state_ledger: list[dict[str, Any]] | None = None,
    dop_fn: Callable[[dict[str, Any], dict[str, Any] | None], list[dict[str, Any]]] | None = None,
) -> dict[str, Any]:
    """Expand each scene into purposeful DoP coverage (WS -> MCU -> CU/OTS) with lens/angle/eyeline/audio."""
    _ = budget
    beats = beat_sheet.get("scenes") or []
    ledger_by_idx = {int(row.get("scene_index", i)): row for i, row in enumerate(state_ledger or [])}
    shots: list[dict[str, Any]] = []
    out_idx = 0

    for pos, beat in enumerate(beats):
        s_idx = int(beat.get("index", pos))
        st = ledger_by_idx.get(s_idx)
        if dop_fn is not None:
            generated = dop_fn(beat, st) or []
            for g in generated:
                shot = dict(g)
                shot.setdefault("index", out_idx)
                shot.setdefault("scene_index", s_idx)
                shot.setdefault("location_id", beat.get("location_id") or (st or {}).get("location_id"))
                shot.setdefault("time_of_day", (st or {}).get("time_of_day") or beat.get("time_of_day") or "day")
                shot.setdefault("focus_character", beat.get("focus_character"))
                shot.setdefault("camera_movement", "static")
                shot.setdefault("transition_out", "cut")
                shot.setdefault("media", "video")
                shots.append(shot)
                out_idx += 1
            continue

        # Deterministic coverage: establishing WS + character MCU/CU/OTS (prevents flat monotony)
        focus = beat.get("focus_character")
        sides = (st or {}).get("screen_sides") or {}
        eyeline = "screen_right" if sides.get(str(focus)) == "left" else "screen_left"
        tod = str((st or {}).get("time_of_day") or beat.get("time_of_day") or "day")
        color_temp = 3200 if tod in ("night", "dusk") else 5600
        has_dialogue = isinstance(beat.get("dialogue"), list) and len(beat.get("dialogue") or []) > 0
        count = 3 if has_dialogue else 2

        for k in range(count):
            sz, angle, lens, dof = _COVERAGE_PATTERN[(pos * 2 + k) % len(_COVERAGE_PATTERN)]
            if k == 0 and pos == 0:
                sz, angle, lens, dof = "WS", "eye_level", 24, "deep"
            shots.append(
                {
                    "index": out_idx,
                    "scene_index": s_idx,
                    "shot_type": "wide" if sz in ("ELS", "WS") else "close" if sz in ("CU", "ECU") else "medium",
                    "shot_size": sz,
                    "camera_angle": angle,
                    "lens_mm": lens,
                    "depth_of_field": dof,
                    "camera_movement": str(beat.get("camera_movement") or "static"),
                    "blocking": f"{focus} screen_{sides.get(str(focus), 'left')}" if focus else "",
                    "eyeline": eyeline,
                    "lighting": str(beat.get("lighting") or (visual_look.lighting_philosophy if visual_look else "")),
                    "key_light_side": "left" if eyeline == "screen_right" else "right",
                    "color_temp_k": color_temp,
                    "time_of_day": tod,
                    "transition": "cut",
                    "transition_out": "j_cut" if has_dialogue and k == count - 1 else "cut",
                    "audio_cue": {
                        "ambient_bed": str((st or {}).get("weather") or "room_tone"),
                        "music_intensity": 0.45 if k == 0 else 0.3,
                        "sfx": [],
                    },
                    "focus_character": focus,
                    "location_id": beat.get("location_id") or (st or {}).get("location_id"),
                    "characters": beat_sheet.get("characters", []),
                    "reuse": None,
                    "flashback": None,
                    "media": "video",
                }
            )
            out_idx += 1

    return {"scenes": shots}
