from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from typing import Any

APPROVAL_STAGES = ("Story", "CanonRefs", "Board", "Picture")


def approvals_path(run_dir: str) -> str:
    return os.path.join(run_dir, "approvals.json")


def default_approvals(*, require_story: bool = True) -> dict[str, Any]:
    now = datetime.now(timezone.utc).isoformat()
    out: dict[str, Any] = {}
    for stage in APPROVAL_STAGES:
        status = "pending" if stage == "Story" and require_story else "skipped"
        out[stage] = {"status": status, "by": None, "at": now if status != "skipped" else None, "note": ""}
    return out


def configure_approvals_for_continuity(
    run_dir: str,
    *,
    continuity_mode: str,
    require_story: bool,
    require_keyframe: bool,
    has_yaml_refs: bool,
) -> dict[str, Any]:
    """CanonRefs skip rules: off skips; lite skips when character YAML refs exist."""
    data = default_approvals(require_story=require_story)
    mode = continuity_mode.lower()
    if mode == "off":
        for stage in ("CanonRefs", "Board", "Picture"):
            data[stage]["status"] = "skipped"
    elif mode == "lite":
        data["CanonRefs"]["status"] = "skipped" if has_yaml_refs else "pending"
        data["Board"]["status"] = "skipped"
        if not require_keyframe:
            data["Picture"]["status"] = "skipped"
    else:
        data["CanonRefs"]["status"] = "pending"
        data["Board"]["status"] = "pending"
        data["Picture"]["status"] = "pending" if require_keyframe else "skipped"
    save_approvals(run_dir, data)
    return data


def _stage_blocks(stage: str, data: dict[str, Any]) -> bool:
    rec = data.get(stage, {})
    status = rec.get("status", "skipped")
    return status in ("pending", "rejected")


def render_allowed(run_dir: str, *, require_story: bool) -> tuple[bool, str | None]:
    data = load_approvals(run_dir)
    if require_story and _stage_blocks("Story", data):
        status = data.get("Story", {}).get("status", "pending")
        return False, f"story_approval_{status}"
    if _stage_blocks("CanonRefs", data):
        status = data.get("CanonRefs", {}).get("status", "pending")
        return False, f"canon_refs_approval_{status}"
    if _stage_blocks("Board", data):
        status = data.get("Board", {}).get("status", "pending")
        return False, f"board_approval_{status}"
    if _stage_blocks("Picture", data):
        status = data.get("Picture", {}).get("status", "pending")
        return False, f"picture_approval_{status}"
    return True, None


def load_approvals(run_dir: str) -> dict[str, Any]:
    path = approvals_path(run_dir)
    if not os.path.isfile(path):
        return default_approvals()
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def save_approvals(run_dir: str, data: dict[str, Any]) -> None:
    path = approvals_path(run_dir)
    os.makedirs(run_dir, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


def approve_stage(
    run_dir: str,
    stage: str,
    *,
    by: str = "operator",
    note: str = "",
    rejected: bool = False,
) -> dict[str, Any]:
    if stage not in APPROVAL_STAGES:
        raise ValueError(f"unknown stage {stage}")
    data = load_approvals(run_dir)
    data[stage] = {
        "status": "rejected" if rejected else "approved",
        "by": by,
        "at": datetime.now(timezone.utc).isoformat(),
        "note": note,
    }
    save_approvals(run_dir, data)
    return data


def story_approved(run_dir: str) -> bool:
    data = load_approvals(run_dir)
    return data.get("Story", {}).get("status") == "approved"