from services.cinema.beat_sheet_schema import normalize_beat_sheet, validate_beat_sheet_payload
from services.cinema.llm_orchestrator import build_beat_sheet
from services.cinema.duration_budgeter import compute_budget
from services.universe.schema import UniverseBible


def test_validate_beat_sheet_requires_scenes():
    errors = validate_beat_sheet_payload({"scenes": [{"narration": "hi"}]}, expected_scene_count=1)
    assert errors == []


def test_build_beat_sheet_stub_when_forced():
    bible = UniverseBible(
        id="u1",
        display_name="U",
        default_aspect_ratio="16:9",
        style_prefix="noir",
    )
    budget = compute_budget(120, {"max_scenes": 24, "min_duration_seconds": 60, "max_duration_seconds": 900})
    sheet = build_beat_sheet(
        premise="Test episode",
        budget=budget,
        universe_id="u1",
        characters=["hero"],
        outfits={"hero": "default"},
        bible=bible,
        force_stub=True,
    )
    assert len(sheet["scenes"]) == budget.scene_count
    assert len(sheet.get("acts", [])) >= 3


def test_normalize_beat_sheet_fills_indices():
    data = {"scenes": [{"narration": "line"}]}
    out = normalize_beat_sheet(
        data,
        premise="p",
        universe_id="u",
        series_id=None,
        characters=["hero"],
        outfits={"hero": "default"},
        default_aspect_ratio="16:9",
    )
    assert out["scenes"][0]["index"] == 0
    assert out["scenes"][0]["focus_character"] == "hero"