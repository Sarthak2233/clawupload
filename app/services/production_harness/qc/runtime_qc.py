from __future__ import annotations

from typing import Any

from services.cinema.duration_budgeter import DurationBudget


def run_planning_qc(
    *,
    budget: DurationBudget,
    beat_sheet: dict,
    shot_list: dict,
    continuity: dict,
) -> dict[str, Any]:
    """Computational QC before render."""
    issues: list[dict[str, str]] = []
    scene_count = len(beat_sheet.get("scenes") or [])
    if scene_count != budget.scene_count:
        issues.append(
            {
                "severity": "warning",
                "code": "scene_count_mismatch",
                "message": f"Beat sheet has {scene_count} scenes; budget expects {budget.scene_count}",
            }
        )
    acts = beat_sheet.get("acts") or []
    if len(acts) < 3 and budget.max_duration_seconds >= 300:
        issues.append(
            {
                "severity": "warning",
                "code": "act_structure_thin",
                "message": "Fewer than 3 acts for long-form episode",
            }
        )
    if continuity.get("status") != "pass":
        for item in continuity.get("issues") or []:
            issues.append({"severity": "error", "code": "continuity", "message": str(item)})
    shot_count = len(shot_list.get("scenes") or [])
    if shot_count and shot_count != scene_count:
        issues.append(
            {
                "severity": "warning",
                "code": "shot_scene_mismatch",
                "message": f"Shot list ({shot_count}) vs scenes ({scene_count})",
            }
        )
    status = "pass"
    if any(i.get("severity") == "error" for i in issues):
        status = "fail"
    elif issues:
        status = "warn"
    return {"status": status, "issues": issues}


def run_master_qc(
    *,
    budget: DurationBudget,
    final_video_path: str | None,
    measured_duration_sec: float | None = None,
) -> dict[str, Any]:
    """Post-render duration check (measured duration optional)."""
    issues: list[dict[str, str]] = []
    if not final_video_path:
        issues.append({"severity": "error", "code": "missing_final", "message": "No final video path"})
    if measured_duration_sec is not None and budget.max_duration_seconds > 0:
        target = budget.max_duration_seconds
        delta = abs(measured_duration_sec - target) / target
        if delta > 0.05:
            issues.append(
                {
                    "severity": "warning",
                    "code": "duration_drift",
                    "message": f"Duration {measured_duration_sec:.1f}s vs budget {target:.1f}s",
                }
            )
    status = "fail" if any(i.get("severity") == "error" for i in issues) else "pass"
    if issues and status == "pass":
        status = "warn"
    return {"status": status, "issues": issues, "final_video": final_video_path}