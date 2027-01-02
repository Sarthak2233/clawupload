from services.cinema.duration_budgeter import compute_budget
from services.production_harness.qc.repair import RepairBudget, attempt_shot_repair
from services.production_harness.qc.runtime_qc import run_planning_qc


def test_planning_qc_fails_on_continuity():
    budget = compute_budget(120, {"max_scenes": 24, "min_duration_seconds": 60, "max_duration_seconds": 900})
    qc = run_planning_qc(
        budget=budget,
        beat_sheet={"scenes": [{"narration": "x"}]},
        shot_list={"scenes": [{"index": 0}]},
        continuity={"status": "fail", "issues": ["outfit mismatch"]},
    )
    assert qc["status"] == "fail"


def test_repair_budget_bounded():
    rb = RepairBudget(max_attempts_per_shot=2)
    assert attempt_shot_repair(shot_index=0, issue={"code": "continuity"}, budget=rb)["ok"]
    assert attempt_shot_repair(shot_index=0, issue={"code": "continuity"}, budget=rb)["ok"]
    third = attempt_shot_repair(shot_index=0, issue={"code": "continuity"}, budget=rb)
    assert third["action"] == "escalate_human"