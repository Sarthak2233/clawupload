import json
from unittest.mock import patch

from pipelines.movie_pipeline import MoviePipeline
from services.production_harness.approvals import approve_stage, configure_approvals_for_continuity


def test_director_writes_screenplay_and_approvals(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("CLAWUPLOAD_NO_CATALOG", "1")
    monkeypatch.setenv("CLAWUPLOAD_REQUIRE_SCRIPT_APPROVAL", "1")
    monkeypatch.setenv("CLAWUPLOAD_CONTINUITY_MODE", "lite")
    root = tmp_path / "universes" / "u1"
    (root / "characters").mkdir(parents=True)
    (root / "universe.yaml").write_text(
        "display_name: T\nschema_version: '1'\ndefault_aspect_ratio: '16:9'\n",
        encoding="utf-8",
    )
    (root / "characters" / "hero.yaml").write_text(
        "display_name: H\nreference_images:\n  - refs/hero.png\noutfits:\n  casual: x\n",
        encoding="utf-8",
    )

    p = MoviePipeline(
        {
            "max_duration_seconds": 180,
            "duration_budget_sec": 120,
            "max_scenes": 12,
            "aspect_ratio": "16:9",
        },
        universe_id="u1",
        premise="Test episode",
        channel="GENERAL",
        characters=["hero"],
        outfits={"hero": "casual"},
        review_only=True,
    )

    stub_beats = {"acts": [{"name": "One", "beats": [{"summary": "Beat A"}]}], "premise": "Test"}
    with (
        patch("services.production_harness.director.UniverseRegistry") as reg_cls,
        patch("services.production_harness.director.build_beat_sheet", return_value=stub_beats),
        patch(
            "services.production_harness.director.resolve_voice_plan",
            return_value=__import__(
                "services.universe.voice_fallback_resolver", fromlist=["VoicePlan"]
            ).VoicePlan(mode="narrator_gtts"),
        ),
        patch("services.production_harness.director.build_shot_list", return_value={"shots": []}),
        patch(
            "services.production_harness.director.audit_continuity",
            return_value={"status": "pass"},
        ),
        patch("services.production_harness.director.review_shot_plan", return_value={}),
        patch(
            "services.production_harness.director.run_planning_qc",
            return_value={"status": "ok"},
        ),
    ):
        from services.universe.registry import UniverseRegistry

        reg_cls.return_value = UniverseRegistry(root=tmp_path / "universes")
        p.run()

    run_dir = tmp_path / "output" / "movies" / "u1" / p.run_id
    assert (run_dir / "screenplay.md").is_file()
    approvals = json.loads((run_dir / "approvals.json").read_text(encoding="utf-8"))
    assert approvals["CanonRefs"]["status"] == "skipped"


def test_canon_refs_pending_blocks_render(tmp_path):
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    configure_approvals_for_continuity(
        str(run_dir),
        continuity_mode="full",
        require_story=False,
        require_keyframe=False,
        has_yaml_refs=False,
    )
    from services.production_harness.approvals import render_allowed

    allowed, reason = render_allowed(str(run_dir), require_story=False)
    assert not allowed
    assert reason and "canon_refs" in reason
    approve_stage(str(run_dir), "CanonRefs", note="ok")
    approve_stage(str(run_dir), "Board", note="ok")
    allowed2, _ = render_allowed(str(run_dir), require_story=False)
    assert allowed2