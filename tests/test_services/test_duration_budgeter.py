from services.cinema.duration_budgeter import compute_budget


def test_compute_budget_clamps_scenes():
    b = compute_budget(300, {"max_duration_seconds": 900, "min_duration_seconds": 60, "max_scenes": 10})
    assert b.scene_count <= 10
    assert b.words_per_scene_ceiling >= 20