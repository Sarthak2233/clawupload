from __future__ import annotations

from typing import Any


def audit_continuity(
    *,
    beat_sheet: dict[str, Any],
    shot_list: dict[str, Any],
    outfits: dict[str, str],
    character_statuses: dict[str, str] | None = None,
    pinned_characters: list[str] | None = None,
    plot_mandates: list[str] | None = None,
) -> dict[str, Any]:
    """Continuity gate: outfits, reuse IDs, plus lifecycle/pinned/plot-mandate warnings."""
    issues: list[str] = []
    warnings: list[str] = []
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

    beat_scenes = beat_sheet.get("scenes") or []
    used_chars: set[str] = set()
    for idx_pos, shot in enumerate(shots):
        idx = shot.get("index", idx_pos)
        fb = shot.get("flashback")
        is_flashback = isinstance(fb, dict) and bool(fb.get("generation_id"))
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

        focus = shot.get("focus_character")
        if focus:
            cid = str(focus)
            used_chars.add(cid)
            if character_statuses and not is_flashback:
                st = str(character_statuses.get(cid) or "active").lower()
                if st in ("departed", "deceased", "flashback_only"):
                    warnings.append(f"shot {idx}: character '{cid}' has status '{st}' in a non-flashback scene")

    # Pinned creator characters check
    for pinned in pinned_characters or []:
        if pinned not in used_chars:
            warnings.append(f"pinned creator character '{pinned}' was omitted from scenes")

    # Creator plot mandates presence check (lightweight keyword overlap check)
    full_text = " ".join(str(s.get("narration") or "") for s in beat_scenes).lower()
    for mandate in plot_mandates or []:
        clean = str(mandate or "").strip()
        if not clean:
            continue
        tokens = [w for w in "".join(ch if ch.isalnum() else " " for ch in clean.lower()).split() if len(w) > 3]
        if tokens and not any(tok in full_text for tok in tokens[:5]):
            warnings.append(f"plot mandate may not be honored in script: '{clean[:80]}'")

    return {
        "status": "pass" if not issues else "fail",
        "issues": issues,
        "warnings": warnings,
    }
