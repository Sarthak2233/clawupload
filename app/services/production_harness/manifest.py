from __future__ import annotations

import re
from typing import Any


CHECKPOINT_STAGES = ("Story", "Board", "Picture", "Sound", "Cut")

_SCENE_INDEX_RE = re.compile(r"scene\s+(\d+)", re.IGNORECASE)


def build_production_manifest(
    *,
    run_id: str,
    universe_id: str,
    out_dir: str,
    beat_sheet: dict,
    shot_list: dict,
    continuity: dict,
    qc_report: dict | None = None,
    final_video: str | None = None,
) -> dict[str, Any]:
    """Human-labeled checkpoint manifest for review UI / operators."""
    scenes = beat_sheet.get("scenes") or []
    narrations = [s.get("narration", "") for s in scenes if s.get("narration")]
    sound_excerpt = " ".join(narrations)[:500]
    return {
        "run_id": run_id,
        "universe_id": universe_id,
        "checkpoints": {
            "Story": {
                "label": "Story",
                "artifact": "beat_sheet.json",
                "path": f"{out_dir}/beat_sheet.json",
                "summary": beat_sheet.get("title") or beat_sheet.get("premise", "")[:280],
                "act_count": len(beat_sheet.get("acts") or []),
            },
            "Board": {
                "label": "Board",
                "artifact": "shot_list.json",
                "path": f"{out_dir}/shot_list.json",
                "shot_count": len((shot_list.get("scenes") or [])),
            },
            "Picture": {
                "label": "Picture",
                "qc_report": "qc_report.json",
                "continuity_status": continuity.get("status"),
                "issues": continuity.get("issues") or [],
                "qc": qc_report,
            },
            "Sound": {
                "label": "Sound",
                "narrator_excerpt": sound_excerpt,
            },
            "Cut": {
                "label": "Cut",
                "final_video": final_video,
            },
        },
    }


def parse_revision_prompt(text: str) -> dict[str, Any]:
    """Map NL revision to harness action (spike for P4 API)."""
    raw = (text or "").strip()
    lower = raw.lower()
    shot_index: int | None = None
    m = _SCENE_INDEX_RE.search(lower)
    if m:
        shot_index = int(m.group(1)) - 1

    if any(w in lower for w in ("shorten", "cold open", "rebudget", "duration")):
        return {"stage": "Story", "action": "rebudget", "shot_index": shot_index, "prompt": raw}

    if any(w in lower for w in ("moodier", "darker", "brighter", "dolly", "regen", "redo", "reshoot")):
        return {
            "stage": "Picture",
            "action": "regen_shot",
            "shot_index": shot_index,
            "prompt": raw,
        }

    if "flashback" in lower or "reuse" in lower:
        return {"stage": "Board", "action": "reuse_shot", "shot_index": shot_index, "prompt": raw}

    return {"stage": "Story", "action": "revise_brief", "shot_index": shot_index, "prompt": raw}