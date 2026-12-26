"""Cinema vertical-local reuse policy (cinema_only; never publish index)."""

from __future__ import annotations

import uuid

import pytest

from services.studio_catalog.api import (
    CinemaCanonReuseService,
    FakeStudioCatalog,
    persist_to_archive,
    verify_blob,
)
from services.studio_catalog.domain.models import (
    CinemaGeneration,
    CinemaReuseQuery,
    CinemaRun,
    MediaBlob,
    MediaType,
    RunStatus,
)


def _blob(tmp_path, catalog: FakeStudioCatalog, data: bytes = b"cinema-png") -> str:
    raw = tmp_path / "raw.png"
    raw.write_bytes(data)
    sha, path, size = persist_to_archive(str(raw), "image")
    blob_id = str(uuid.uuid4())
    catalog.blobs.upsert_blob(
        MediaBlob(
            id=blob_id,
            sha256=sha,
            file_path=path,
            media_type=MediaType.IMAGE,
            byte_size=size,
        )
    )
    assert verify_blob(path, sha)
    return blob_id


def test_reject_reuse_wrong_universe(tmp_path):
    catalog = FakeStudioCatalog()
    blob_id = _blob(tmp_path, catalog)
    run_a = str(uuid.uuid4())
    catalog.cinema_runs.create_run(
        CinemaRun(
            id=run_a,
            universe_id="u_a",
            profile="movie_16x9",
            premise="p",
            aspect_ratio="16:9",
            duration_budget_sec=90.0,
            channel="GENERAL",
            status=RunStatus.COMPLETED,
            started_at="now",
        )
    )
    gen_id = str(uuid.uuid4())
    catalog.cinema_generations.add_generation(
        CinemaGeneration(
            id=gen_id,
            run_id=run_a,
            universe_id="u_a",
            kind="image",
            source="openrouter",
            canonical_hash="abc",
            reused_blob_id=blob_id,
            character_id="hero",
            outfit_preset="casual",
        )
    )

    q = CinemaReuseQuery(
        universe_id="u_b",
        aspect_ratio="16:9",
        profile="movie_16x9",
        source_generation_id=gen_id,
        usage_role="flashback",
    )
    assert catalog.cinema_generations.find_reuse(q) is None


def test_flashback_same_universe(tmp_path):
    catalog = FakeStudioCatalog()
    blob_id = _blob(tmp_path, catalog)
    run_id = str(uuid.uuid4())
    catalog.cinema_runs.create_run(
        CinemaRun(
            id=run_id,
            universe_id="ex",
            profile="movie_16x9",
            premise="p",
            aspect_ratio="16:9",
            duration_budget_sec=90.0,
            channel="GENERAL",
            status=RunStatus.COMPLETED,
            started_at="now",
        )
    )
    gen_id = str(uuid.uuid4())
    catalog.cinema_generations.add_generation(
        CinemaGeneration(
            id=gen_id,
            run_id=run_id,
            universe_id="ex",
            kind="image",
            source="openrouter",
            canonical_hash="hash1",
            reused_blob_id=blob_id,
            character_id="hero",
            outfit_preset="casual",
        )
    )

    q = CinemaReuseQuery(
        universe_id="ex",
        aspect_ratio="16:9",
        profile="movie_16x9",
        character_id="hero",
        outfit_preset="casual",
        source_generation_id=gen_id,
        usage_role="flashback",
    )
    hit = catalog.cinema_generations.find_reuse(q)
    assert hit is not None
    assert hit.id == gen_id


def test_character_mismatch_rejects(tmp_path):
    catalog = FakeStudioCatalog()
    blob_id = _blob(tmp_path, catalog)
    run_id = str(uuid.uuid4())
    catalog.cinema_runs.create_run(
        CinemaRun(
            id=run_id,
            universe_id="ex",
            profile="movie_16x9",
            premise="p",
            aspect_ratio="16:9",
            duration_budget_sec=90.0,
            channel="GENERAL",
            status=RunStatus.COMPLETED,
            started_at="now",
        )
    )
    gen_id = str(uuid.uuid4())
    catalog.cinema_generations.add_generation(
        CinemaGeneration(
            id=gen_id,
            run_id=run_id,
            universe_id="ex",
            kind="image",
            source="openrouter",
            reused_blob_id=blob_id,
            character_id="hero",
        )
    )

    q = CinemaReuseQuery(
        universe_id="ex",
        aspect_ratio="16:9",
        profile="movie_16x9",
        character_id="villain",
        source_generation_id=gen_id,
        usage_role="flashback",
    )
    assert catalog.cinema_generations.find_reuse(q) is None


def test_canon_reuse_service_copies_file(tmp_path):
    catalog = FakeStudioCatalog()
    blob_id = _blob(tmp_path, catalog)
    src_run = str(uuid.uuid4())
    consumer = str(uuid.uuid4())
    catalog.cinema_runs.create_run(
        CinemaRun(
            id=src_run,
            universe_id="ex",
            profile="movie_16x9",
            premise="p",
            aspect_ratio="16:9",
            duration_budget_sec=90.0,
            channel="GENERAL",
            status=RunStatus.COMPLETED,
            started_at="now",
        )
    )
    catalog.cinema_runs.create_run(
        CinemaRun(
            id=consumer,
            universe_id="ex",
            profile="movie_16x9",
            premise="p2",
            aspect_ratio="16:9",
            duration_budget_sec=90.0,
            channel="GENERAL",
            status=RunStatus.RUNNING,
            started_at="now",
        )
    )
    gen_id = str(uuid.uuid4())
    catalog.cinema_generations.add_generation(
        CinemaGeneration(
            id=gen_id,
            run_id=src_run,
            universe_id="ex",
            kind="image",
            source="openrouter",
            reused_blob_id=blob_id,
        )
    )

    svc = CinemaCanonReuseService(catalog)
    dest = tmp_path / "out.png"
    ok = svc.try_reuse_shot_file(
        query=CinemaReuseQuery(
            universe_id="ex",
            aspect_ratio="16:9",
            profile="movie_16x9",
            source_generation_id=gen_id,
            usage_role="flashback",
        ),
        consumer_run_id=consumer,
        dest_path=str(dest),
    )
    assert ok and dest.is_file()


def test_exact_canonical_within_universe(tmp_path):
    catalog = FakeStudioCatalog()
    blob_id = _blob(tmp_path, catalog)
    run_id = str(uuid.uuid4())
    catalog.cinema_runs.create_run(
        CinemaRun(
            id=run_id,
            universe_id="u1",
            profile="movie_16x9",
            premise="p",
            aspect_ratio="16:9",
            duration_budget_sec=90.0,
            channel="GENERAL",
            status=RunStatus.COMPLETED,
            started_at="now",
        )
    )
    catalog.cinema_generations.add_generation(
        CinemaGeneration(
            id=str(uuid.uuid4()),
            run_id=run_id,
            universe_id="u1",
            kind="image",
            source="openrouter",
            canonical_hash="same-hash",
            reused_blob_id=blob_id,
        )
    )

    q = CinemaReuseQuery(
        universe_id="u1",
        aspect_ratio="16:9",
        profile="movie_16x9",
        kind="image",
        canonical_hash="same-hash",
        usage_role="establishing",
    )
    assert catalog.cinema_generations.find_reuse(q) is not None

    q_other = CinemaReuseQuery(
        universe_id="u2",
        aspect_ratio="16:9",
        profile="movie_16x9",
        kind="image",
        canonical_hash="same-hash",
        usage_role="establishing",
    )
    assert catalog.cinema_generations.find_reuse(q_other) is None