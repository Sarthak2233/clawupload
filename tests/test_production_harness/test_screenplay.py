from services.production_harness.screenplay import beat_sheet_to_screenplay_md


def test_screenplay_export_includes_beats():
    md = beat_sheet_to_screenplay_md(
        {
            "premise": "A signal in the void",
            "acts": [{"name": "Act I", "beats": [{"summary": "Hero wakes", "location": "Station"}]}],
        }
    )
    assert "A signal in the void" in md
    assert "Hero wakes" in md
    assert "Station" in md