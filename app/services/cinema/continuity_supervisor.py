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
    state_ledger: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Continuity gate: outfits, reuse IDs, lifecycle, plot mandates, and cinematography invariants."""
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
    is_expanded = any("scene_index" in s for s in shots)
    if scene_count is not None and not is_expanded and len(shots) != scene_count:
        issues.append("scene_count does not match shot_list length")

    beat_scenes = beat_sheet.get("scenes") or []
    used_chars: set[str] = set()
    prev_shot: dict[str, Any] | None = None
    same_size_run = 0
    prev_size = ""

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

        # Cinematography checks (time_of_day jump, location teleport, 180-deg eyeline flip, shot monotony)
        loc = str(shot.get("location_id") or "")
        tod = str(shot.get("time_of_day") or "")
        eyeline = str(shot.get("eyeline") or "")
        sz = str(shot.get("shot_size") or "")
        trans_prev = str((prev_shot or {}).get("transition_out") or (prev_shot or {}).get("transition") or "cut")

        if prev_shot is not None:
            p_loc = str(prev_shot.get("location_id") or "")
            p_tod = str(prev_shot.get("time_of_day") or "")
            p_focus = str(prev_shot.get("focus_character") or "")
            p_eye = str(prev_shot.get("eyeline") or "")

            if loc and p_loc and loc == p_loc and tod and p_tod and tod != p_tod and trans_prev == "cut":
                warnings.append(
                    f"shot {idx}: abrupt time_of_day jump ({p_tod} -> {tod}) in same location '{loc}' without transition"
                )
            if loc and p_loc and loc != p_loc and trans_prev == "cut":
                warnings.append(
                    f"shot {idx}: location teleport ({p_loc} -> {loc}) on hard cut; consider establishing shot or dissolve"
                )
            if (
                loc
                and p_loc
                and loc == p_loc
                and focus
                and p_focus
                and str(focus) == p_focus
                and eyeline
                and p_eye
                and eyeline != p_eye
            ):
                warnings.append(
                    f"shot {idx}: possible 180-degree eyeline flip for '{focus}' ({p_eye} -> {eyeline})"
                )

        if sz and sz == prev_size:
            same_size_run += 1
            if same_size_run >= 3:
                warnings.append(f"shot {idx}: shot-size monotony ({same_size_run} identical '{sz}' shots in a row)")
        else:
            prev_size = sz
            same_size_run = 1 if sz else 0

        prev_shot = shot

    # Dropped persistent prop check via scene state ledger
    if state_ledger and len(state_ledger) >= 2:
        prev_props = state_ledger[0].get("props_held") or {}
        for row in state_ledger[1:]:
            cur_props = row.get("props_held") or {}
            for cid, p_list in prev_props.items():
                missing = [p for p in p_list if p not in (cur_props.get(cid) or [])]
                if missing:
                    warnings.append(f"scene {row.get('scene_index')}: '{cid}' dropped prop(s): {', '.join(missing)}")
            prev_props = cur_props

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
