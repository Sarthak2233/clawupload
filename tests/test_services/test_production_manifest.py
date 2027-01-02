from services.production_harness.manifest import build_production_manifest, parse_revision_prompt


def test_parse_revision_regen_shot():
    rev = parse_revision_prompt("Make scene 12 moodier with a slower dolly in")
    assert rev["action"] == "regen_shot"
    assert rev["shot_index"] == 11


def test_production_manifest_checkpoints():
    manifest = build_production_manifest(
        run_id="r1",
        universe_id="u1",
        out_dir="/tmp/out",
        beat_sheet={"title": "Ep1", "scenes": [{"narration": "Hello world"}]},
        shot_list={"scenes": [{"index": 0}]},
        continuity={"status": "pass"},
        qc_report={"status": "pass"},
    )
    assert "Story" in manifest["checkpoints"]
    assert manifest["checkpoints"]["Board"]["shot_count"] == 1