from unittest.mock import patch

from pipelines.movie_pipeline import MoviePipeline
from services.universe.registry import UniverseRegistry
from services.universe.voice_fallback_resolver import VoicePlan


def test_movie_pipeline_render_invokes_assembler(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("CLAWUPLOAD_NO_CATALOG", "1")
    monkeypatch.setenv("CLAWUPLOAD_REQUIRE_SCRIPT_APPROVAL", "0")
    monkeypatch.setenv("CLAWUPLOAD_CONTINUITY_MODE", "off")
    root = tmp_path / "universes" / "test_u"
    (root / "characters").mkdir(parents=True)
    (root / "universe.yaml").write_text(
        "display_name: T\nschema_version: '1'\ndefault_aspect_ratio: '16:9'\n",
        encoding="utf-8",
    )
    (root / "characters" / "hero.yaml").write_text(
        "display_name: H\noutfits:\n  casual: x\n", encoding="utf-8"
    )

    p = MoviePipeline(
        {
            "max_duration_seconds": 180,
            "min_duration_seconds": 60,
            "duration_budget_sec": 120,
            "max_scenes": 24,
            "aspect_ratio": "16:9",
        },
        universe_id="test_u",
        premise="The hero finds a signal",
        channel="GENERAL",
        characters=["hero"],
        outfits={"hero": "casual"},
        review_only=False,
    )

    def fake_compose(**kwargs):
        out = kwargs["output_dir"]
        final = tmp_path / out if not str(out).startswith("/") else __import__("pathlib").Path(out)
        final.mkdir(parents=True, exist_ok=True)
        path = final / "final.mp4"
        path.write_bytes(b"mp4")
        return str(path)

    with (
        patch(
            "services.production_harness.director.resolve_voice_plan",
            return_value=VoicePlan(mode="narrator_gtts"),
        ),
        patch(
            "services.production_harness.director.UniverseRegistry",
            lambda: UniverseRegistry(root=tmp_path / "universes"),
        ),
        patch(
            "services.production_harness.director.compose_movie_mp4",
            side_effect=fake_compose,
        ),
    ):
        p.run()

    manifest = tmp_path / "output" / "movies" / "test_u" / p.run_id / "manifest.json"
    data = __import__("json").loads(manifest.read_text(encoding="utf-8"))
    assert "final_video" in data