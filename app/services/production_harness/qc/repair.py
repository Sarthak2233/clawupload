from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Any


@dataclass
class RepairBudget:
    max_attempts_per_shot: int = field(
        default_factory=lambda: int(os.getenv("CLAWUPLOAD_CINEMA_REPAIR_MAX", "2"))
    )
    attempts: dict[int, int] = field(default_factory=dict)

    def can_retry(self, shot_index: int) -> bool:
        return self.attempts.get(shot_index, 0) < self.max_attempts_per_shot

    def record(self, shot_index: int) -> None:
        self.attempts[shot_index] = self.attempts.get(shot_index, 0) + 1


def attempt_shot_repair(
    *,
    shot_index: int,
    issue: dict[str, Any],
    budget: RepairBudget,
) -> dict[str, Any]:
    """Bounded repair decision for a single shot."""
    if not budget.can_retry(shot_index):
        return {
            "shot_index": shot_index,
            "action": "escalate_human",
            "ok": False,
            "reason": "repair_budget_exhausted",
        }
    budget.record(shot_index)
    code = issue.get("code", "")
    action = "regen_still"
    if code in ("continuity", "shot_quality"):
        action = "regen_still"
    elif code == "duration_drift":
        action = "rebudget"
    return {"shot_index": shot_index, "action": action, "ok": True, "issue": issue}