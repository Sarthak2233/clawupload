"""Deterministic scene-to-scene continuity state ledger (weather, wardrobe, props, 180-deg sides)."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class SceneState:
    scene_index: int
    location_id: str | None = None
    time_of_day: str = "day"
    weather: str = "clear"
    wardrobe_condition: dict[str, str] = field(default_factory=dict)
    injuries: dict[str, str] = field(default_factory=dict)
    props_held: dict[str, list[str]] = field(default_factory=dict)
    screen_sides: dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def build_scene_state_ledger(
    beat_sheet: dict[str, Any],
    *,
    locations: dict[str, Any] | None = None,
    characters: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Carry forward time_of_day, weather, wardrobe_condition, injuries, props, and 180-deg screen sides."""
    _ = locations
    cur_time = "day"
    cur_weather = "clear"
    cur_location: str | None = None
    wardrobe: dict[str, str] = {}
    injuries: dict[str, str] = {}
    props: dict[str, list[str]] = {}
    if characters:
        for cid, sheet in characters.items():
            sig = list(getattr(sheet, "signature_props", None) or [])
            if sig:
                props[cid] = list(sig)
    screen_sides: dict[str, str] = {}

    ledger: list[dict[str, Any]] = []
    for pos, scene in enumerate(beat_sheet.get("scenes") or []):
        idx = int(scene.get("index", pos))
        loc = scene.get("location_id")
        loc_str = str(loc).strip() if loc else cur_location
        if loc_str != cur_location:
            # Reset 180-deg screen sides only on genuine location change
            screen_sides = {}
            cur_location = loc_str

        if scene.get("time_of_day"):
            cur_time = str(scene["time_of_day"]).strip().lower()
        if scene.get("weather"):
            cur_weather = str(scene["weather"]).strip().lower()

        changes = scene.get("state_changes") if isinstance(scene.get("state_changes"), dict) else {}
        for cid, cond in (changes.get("wardrobe_condition") or {}).items():
            wardrobe[str(cid)] = str(cond)
        for cid, inj in (changes.get("injuries") or {}).items():
            injuries[str(cid)] = str(inj)
        for cid, add_list in (changes.get("props_add") or {}).items():
            bucket = list(props.get(str(cid)) or [])
            for item in add_list or []:
                s_item = str(item)
                if s_item not in bucket:
                    bucket.append(s_item)
            props[str(cid)] = bucket
        for cid, rm_list in (changes.get("props_remove") or {}).items():
            bucket = list(props.get(str(cid)) or [])
            props[str(cid)] = [x for x in bucket if x not in set(str(r) for r in (rm_list or []))]

        # Assign stable left/right screen sides for speakers / focus character (180-deg axis)
        participants: list[str] = []
        focus = scene.get("focus_character")
        if focus:
            participants.append(str(focus))
        for turn in scene.get("dialogue") or []:
            if isinstance(turn, dict) and turn.get("speaker"):
                sp = str(turn["speaker"])
                if sp not in participants:
                    participants.append(sp)
        for sp in participants:
            if sp not in screen_sides:
                side = "left" if sum(1 for v in screen_sides.values() if v == "left") <= sum(
                    1 for v in screen_sides.values() if v == "right"
                ) else "right"
                screen_sides[sp] = side

        ledger.append(
            SceneState(
                scene_index=idx,
                location_id=cur_location,
                time_of_day=cur_time,
                weather=cur_weather,
                wardrobe_condition=dict(wardrobe),
                injuries=dict(injuries),
                props_held={k: list(v) for k, v in props.items() if v},
                screen_sides=dict(screen_sides),
            ).to_dict()
        )
    return ledger
