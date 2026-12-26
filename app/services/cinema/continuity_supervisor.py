from __future__ import annotations

from typing import Any


def audit_continuity(
    *,
    beat_sheet: dict[str, Any],
    shot_list: dict[str, Any],
    outfits: dict[str, str],
) -> dict[str, Any]:
    """Light continuity gate: outfits locked per character in beat sheet."""
    issues: list[str] = []
    expected_outfits = beat_sheet.get("outfits") or {}
    for char_id, preset in outfits.items():
        if char_id not in expected_outfits:
            issues.append(f"missing outfit in beat_sheet for {char_id}")
        elif expected_outfits.get(char_id) != preset:
            issues.append(f"outfit mismatch for {char_id}")
    scene_count = beat_sheet.get("scene_count")
    shots = shot_list.get("scenes") or []
    if scene_count is not None and len(shots) != scene_count:
        issues.append("scene_count does not match shot_list length")

    for shot in shots:
        idx = shot.get("index", "?")
        fb = shot.get("flashback")
        if fb is not None and isinstance(fb, dict):
            gen_id = fb.get("generation_id")
            if gen_id and str(gen_id).startswith("publish_"):
                issues.append(f"shot {idx}: flashback must use cinema generation id, not publish")
            if not gen_id:
                issues.append(f"shot {idx}: flashback missing generation_id")
        reuse = shot.get("reuse")
        if reuse is not None and isinstance(reuse, dict):
            if str(reuse.get("generation_id", "")).startswith("publish_"):
                issues.append(f"shot {idx}: reuse must use cinema generation id, not publish")

    return {
        "status": "pass" if not issues else "fail",
        "issues": issues,
    }