"""Cinema vertical studio catalog: port, session, flashback bridge."""

from __future__ import annotations

import json
import uuid

import pytest

from services.studio_catalog.api import (
    CinemaReuseService,
    FakeStudioCatalog,
    SqliteStudioCatalog,
    cinema_catalog_session,
    file_sha256,
    reset_studio_catalog_cache,
)
from services.studio_catalog.domain.models import (
    CinemaRun,
    CinemaUniverse,
    GenerationKind,
    MediaBlob,
    MediaType,
    PublishGeneration,
    PublishRun,
    RunStatus,
)


def test_fake_cinema_universe_upsert_and_run():
    catalog = FakeStudioCatalog()
    catalog.cinema_universes.upsert(
        CinemaUniverse(
            id="u1",
            display_name="U1",
            root_path="/universes/u1",
            default_aspect_ratio="16:9",
            yaml_revision="1",
        )
    )
    run = CinemaRun(
        id=str(uuid.uuid4()),
        universe_id="u1",
        profile="movie_16x9",
        premise="p",
        aspect_ratio="16:9",
        duration_budget_sec=120.0,
        channel="GENERAL",
        status=RunStatus.RUNNING,
        started_at="now",
    )
    catalog.cinema_runs.create_run(run)
    assert catalog.cinema_runs.get_run(run.id) is not None


def test_sqlite_cinema_session_records_generations(tmp_path, monkeypatch):
    db = tmp_path / "cat.db"
    monkeypatch.setenv("CLAWUPLOAD_CATALOG_DSN", f"sqlite:///{db}")
    reset_studio_catalog_cache()

    catalog = SqliteStudioCatalog(f"sqlite:///{db}")
    catalog.migrate()
    catalog.cinema_universes.upsert(
        CinemaUniverse(
            id="ex",
            display_name="Ex",
            root_path=str(tmp_path),
            default_aspect_ratio="16:9",
            yaml_revision="1",
        )
    )

    with cinema_catalog_session(
        universe_id="ex",
        profile="movie_16x9",
        premise="signal",
        aspect_ratio="16:9",
        duration_budget_sec=90.0,
        channel="GENERAL",
    ) as run_id:
        catalog.cinema_generations.add_planning_artifact(
            run_id=run_id,
            universe_id="ex",
            kind="beat_sheet",
            payload={"scenes": 3},
        )

    run = catalog.cinema_runs.get_run(run_id)
    assert run is not None
    assert run.status == RunStatus.COMPLETED
    gens = catalog.cinema_generations.list_for_run(run_id)
    assert len(gens) == 1
    assert gens[0].kind == "beat_sheet"


def test_flashback_records_bridge(tmp_path):
    catalog = FakeStudioCatalog()
    pub_run = str(uuid.uuid4())
    catalog.create_run(
        PublishRun(
            id=pub_run,
            pipeline="shorts",
            profile="shorts_idea",
            topic="t",
            aspect_ratio="9:16",
            channel="TECH",
            status=RunStatus.COMPLETED,
            started_at="now",
        )
    )
    blob_id = str(uuid.uuid4())
    src = tmp_path / "b.png"
    src.write_bytes(b"png")
    sha = file_sha256(str(src))
    catalog.upsert_blob(
        MediaBlob(
            id=blob_id,
            sha256=sha,
            file_path=str(src),
            media_type=MediaType.IMAGE,
            byte_size=3,
            created_at="now",
        )
    )
    pub_gen_id = str(uuid.uuid4())
    catalog.add_generation(
        PublishGeneration(
            id=pub_gen_id,
            run_id=pub_run,
            kind=GenerationKind.IMAGE,
            canonical_hash="h",
            source="openrouter",
            created_at="now",
            channel="TECH",
            blob_id=blob_id,
            blob_path=str(src),
        )
    )

    cinema_run = str(uuid.uuid4())
    catalog.cinema_runs.create_run(
        CinemaRun(
            id=cinema_run,
            universe_id="u1",
            profile="movie_9x16",
            premise="p",
            aspect_ratio="9:16",
            duration_budget_sec=60.0,
            channel="GENERAL",
            status=RunStatus.RUNNING,
            started_at="now",
        )
    )
    svc = CinemaReuseService(catalog)
    dest = tmp_path / "reuse.png"
    hit = svc.try_flashback_blob(
        publish_generation_id=pub_gen_id,
        consumer_run_id=cinema_run,
        consumer_generation_id=str(uuid.uuid4()),
        dest_path=str(dest),
        allow_cross_pipeline_broll=True,
        usage_role="flashback",
    )
    assert hit is True
    assert dest.is_file()
    assert len(catalog.vertical_blob_bridge.list_for_run(cinema_run)) == 1


def test_publish_exact_reuse_respects_aspect(tmp_path):
    catalog = SqliteStudioCatalog(f"sqlite:///{tmp_path / 'a.db'}")
    catalog.migrate()
    run_916 = str(uuid.uuid4())
    run_169 = str(uuid.uuid4())
    catalog.publish_runs.create_run(
        PublishRun(
            id=run_916,
            pipeline="shorts",
            profile="shorts_idea",
            topic="t",
            aspect_ratio="9:16",
            channel="CH",
            status=RunStatus.COMPLETED,
            started_at="now",
        )
    )
    catalog.publish_runs.create_run(
        PublishRun(
            id=run_169,
            pipeline="shorts",
            profile="shorts_idea",
            topic="t2",
            aspect_ratio="16:9",
            channel="CH",
            status=RunStatus.COMPLETED,
            started_at="now",
        )
    )
    blob_id = str(uuid.uuid4())
    catalog.blobs.upsert_blob(
        MediaBlob(
            id=blob_id,
            sha256="x",
            file_path="/dev/null",
            media_type=MediaType.IMAGE,
            created_at="now",
        )
    )
    gen_id = str(uuid.uuid4())
    catalog.publish_generations.add_generation(
        PublishGeneration(
            id=gen_id,
            run_id=run_169,
            kind=GenerationKind.IMAGE,
            canonical_hash="same",
            source="openrouter",
            created_at="now",
            channel="CH",
            blob_id=blob_id,
        )
    )
    catalog.blobs.link_generation_blob(gen_id, blob_id, "primary")

    from services.studio_catalog.domain.models import PublishReuseQuery

    miss = catalog.publish_generations.find_exact_reuse(
        PublishReuseQuery(
            canonical_hash="same",
            aspect_ratio="9:16",
            pipeline="shorts",
            profile="shorts_idea",
            channel="CH",
            kind=GenerationKind.IMAGE,
        )
    )
    assert miss is None