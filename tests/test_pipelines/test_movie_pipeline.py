from unittest.mock import patch

from pipelines.movie_pipeline import MoviePipeline
from services.universe.registry import UniverseRegistry
from services.universe.voice_fallback_resolver import VoicePlan


def test_movie_pipeline_review_only_writes_manifest(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("CLAWUPLOAD_NO_CATALOG", "1")
    root = tmp_path / "universes" / "test_u"
    (root / "characters").mkdir(parents=True)
    (root / "universe.yaml").write_text(
        "display_name: T\nschema_version: '1'\n", encoding="utf-8"
    )
    (root / "characters" / "hero.yaml").write_text(
        "display_name: H\nspeaker_wav: /x.wav\noutfits:\n  casual: x\n", encoding="utf-8"
    )

    p = MoviePipeline(
        {
            "max_duration_seconds": 180,
            "min_duration_seconds": 60,
            "duration_budget_sec": 120,
            "max_scenes": 24,
        },
        universe_id="test_u",
        premise="The hero finds a signal",
        channel="GENERAL",
        characters=["hero"],
        outfits={"hero": "casual"},
        review_only=True,
    )

    with (
        patch(
            "services.production_harness.director.resolve_voice_plan",
            return_value=VoicePlan(mode="narrator_gtts"),
        ),
        patch(
            "services.production_harness.director.UniverseRegistry",
            lambda: UniverseRegistry(root=tmp_path / "universes"),
        ),
    ):
        p.run()

    run_dir = tmp_path / "output" / "movies" / "test_u" / p.run_id
    assert (run_dir / "manifest.json").is_file()
    assert (run_dir / "qc_report.json").is_file()
    assert (run_dir / "production_manifest.json").is_file()
    assert (run_dir / "continuity_report.json").is_file()
    report = __import__("json").loads(
        (run_dir / "continuity_report.json").read_text(encoding="utf-8")
    )
    assert report["status"] == "pass"