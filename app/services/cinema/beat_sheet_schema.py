from __future__ import annotations

from typing import Any


def validate_beat_sheet_payload(data: dict[str, Any], *, expected_scene_count: int) -> list[str]:
    """Return validation error messages; empty list means acceptable."""
    errors: list[str] = []
    scenes = data.get("scenes")
    if not isinstance(scenes, list):
        errors.append("scenes must be a list")
        return errors
    if len(scenes) != expected_scene_count:
        errors.append(f"scenes length {len(scenes)} != expected {expected_scene_count}")
    acts = data.get("acts")
    if acts is not None and isinstance(acts, list) and len(acts) < 3:
        errors.append("acts should have at least 3 entries for long-form episodes")
    for i, scene in enumerate(scenes):
        if not isinstance(scene, dict):
            errors.append(f"scene {i} not an object")
            continue
        if "narration" not in scene:
            errors.append(f"scene {i} missing narration")
    return errors


def normalize_beat_sheet(
    data: dict[str, Any],
    *,
    premise: str,
    universe_id: str,
    series_id: str | None,
    characters: list[str],
    outfits: dict[str, str],
    default_aspect_ratio: str,
) -> dict[str, Any]:
    """Ensure standard keys exist for downstream cinema services."""
    out = dict(data)
    out.setdefault("premise", premise)
    out.setdefault("universe_id", universe_id)
    out.setdefault("series_id", series_id)
    out.setdefault("characters", characters)
    out.setdefault("outfits", outfits)
    out.setdefault("default_aspect_ratio", default_aspect_ratio)
    out["scene_count"] = len(out.get("scenes") or [])
    scenes = out.get("scenes") or []
    for i, scene in enumerate(scenes):
        scene.setdefault("index", i)
        lead = scene.get("focus_character") or (characters[i % len(characters)] if characters else "narrator")
        scene.setdefault("focus_character", lead)
        scene.setdefault("outfit", outfits.get(lead, scene.get("outfit", "")))
    return out