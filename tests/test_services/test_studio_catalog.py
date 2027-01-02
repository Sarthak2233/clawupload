"""Studio catalog M0: portability + publish reuse."""

from __future__ import annotations

import uuid

import pytest

from services.studio_catalog.api import (
    FakeStudioCatalog,
    PublishCatalogContext,
    PublishReuseService,
    SqliteStudioCatalog,
    file_sha256,
    reset_publish_catalog_context,
    reset_studio_catalog_cache,
    scene_visual_hash,
    set_publish_catalog_context,
)
from services.studio_catalog.backends.sqlite.connection import resolve_sqlite_path
from services.studio_catalog.backends.sqlite.migrate import migrate
from services.studio_catalog.domain.models import (
    GenerationKind,
    MediaBlob,
    MediaType,
    PublishGeneration,
    PublishRun,
    RunStatus,
)


def test_canonical_hash_stable():
    a = scene_visual_hash(
        visual_prompt="A cat on a roof",
        aspect_ratio="9:16",
        pipeline="shorts",
        profile="shorts_idea",
        channel="TECH",
    )
    b = scene_visual_hash(
        visual_prompt="  a cat on a roof ",
        aspect_ratio="9:16",
        pipeline="shorts",
        profile="shorts_idea",
        channel="TECH",
    )
    assert a == b


def test_fake_catalog_exact_reuse(tmp_path):
    catalog = FakeStudioCatalog()
    run_id = str(uuid.uuid4())
    catalog.create_run(
        PublishRun(
            id=run_id,
            pipeline="shorts",
            profile="shorts_idea",
            topic="t",
            aspect_ratio="9:16",
            channel="TECH",
            status=RunStatus.RUNNING,
            started_at="now",
        )
    )
    canonical = scene_visual_hash(
        visual_prompt="prompt",
        aspect_ratio="9:16",
        pipeline="shorts",
        profile="shorts_idea",
        channel="TECH",
    )
    gen_id = str(uuid.uuid4())
    blob_id = str(uuid.uuid4())
    src = tmp_path / "src.png"
    src.write_bytes(b"png")
    sha = file_sha256(str(src))
    catalog.upsert_blob(
        MediaBlob(
            id=blob_id,
            sha256=sha,
            file_path=str(src),
            media_type=MediaType.IMAGE,
        )
    )
    catalog.add_generation(
        PublishGeneration(
            id=gen_id,
            run_id=run_id,
            kind=GenerationKind.IMAGE,
            canonical_hash=canonical,
            source="openrouter",
            channel="TECH",
            scope="channel_scoped",
            blob_id=blob_id,
            blob_path=str(src),
        )
    )

    token = set_publish_catalog_context(
        PublishCatalogContext(
            run_id=str(uuid.uuid4()),
            pipeline="shorts",
            profile="shorts_idea",
            aspect_ratio="9:16",
            channel="TECH",
            catalog_enabled=True,
        )
    )
    try:
        svc = PublishReuseService(catalog)  # type: ignore[arg-type]
        svc._config.reuse_ratio = 1.0
        dest = tmp_path / "out.png"
        hit = svc.try_reuse_scene_file(
            visual_prompt="prompt",
            scene_index=1,
            kind=GenerationKind.IMAGE,
            dest_path=str(dest),
        )
        assert hit is True
        assert dest.read_bytes() == b"png"
    finally:
        reset_publish_catalog_context(token)


def test_sqlite_migrations_apply(tmp_path, monkeypatch):
    db_path = tmp_path / "test.db"
    monkeypatch.setenv("CLAWUPLOAD_CATALOG_DSN", f"sqlite:///{db_path}")
    reset_studio_catalog_cache()
    cat = SqliteStudioCatalog(f"sqlite:///{db_path}")
    migrate(cat._conn)
    version = cat._conn.execute("SELECT MAX(version) FROM schema_migrations").fetchone()[0]
    assert version == 3
    tables = {
        row[0]
        for row in cat._conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()
    }
    assert "publish_runs" in tables
    assert "cinema_universes" in tables
    assert "vertical_blob_bridge_audit" in tables
    cat.close()
    reset_studio_catalog_cache()


def test_resolve_sqlite_path():
    assert resolve_sqlite_path("sqlite:///output/clawupload_studio.db").endswith(
        "clawupload_studio.db"
    )


def test_canonical_hash_ignores_channel_and_niche():
    a = scene_visual_hash(
        visual_prompt="A cat on a roof",
        aspect_ratio="9:16",
        pipeline="shorts",
        profile="shorts_idea",
        channel="TECH",
        niche="philosophy",
    )
    b = scene_visual_hash(
        visual_prompt="A cat on a roof",
        aspect_ratio="9:16",
        pipeline="shorts",
        profile="shorts_idea",
        channel="COOKING",
        niche="history",
    )
    assert a == b


def _seed_publish_asset(catalog, tmp_path, *, prompt: str, channel: str, integrity: str = "ok"):
    run_id = str(uuid.uuid4())
    catalog.create_run(
        PublishRun(
            id=run_id,
            pipeline="shorts",
            profile="shorts_idea",
            topic="t",
            aspect_ratio="9:16",
            channel=channel,
            status=RunStatus.RUNNING,
            started_at="now",
        )
    )
    canonical = scene_visual_hash(
        visual_prompt=prompt,
        aspect_ratio="9:16",
        pipeline="shorts",
        profile="shorts_idea",
        channel=channel,
    )
    gen_id = str(uuid.uuid4())
    blob_id = str(uuid.uuid4())
    src = tmp_path / f"{blob_id}.png"
    src.write_bytes(b"png-bytes")
    sha = file_sha256(str(src))
    catalog.upsert_blob(
        MediaBlob(
            id=blob_id,
            sha256=sha,
            file_path=str(src),
            media_type=MediaType.IMAGE,
            integrity_status=integrity,
        )
    )
    catalog.add_generation(
        PublishGeneration(
            id=gen_id,
            run_id=run_id,
            kind=GenerationKind.IMAGE,
            canonical_hash=canonical,
            source="openrouter",
            channel=channel,
            scope="channel_scoped",
            prompt_normalized=prompt,
            blob_id=blob_id,
            blob_path=str(src),
        )
    )
    return gen_id


def _reuse_as(channel: str, prompt: str, dest, catalog) -> bool:
    token = set_publish_catalog_context(
        PublishCatalogContext(
            run_id=str(uuid.uuid4()),
            pipeline="shorts",
            profile="shorts_idea",
            aspect_ratio="9:16",
            channel=channel,
            catalog_enabled=True,
        )
    )
    try:
        svc = PublishReuseService(catalog)  # type: ignore[arg-type]
        svc._config.reuse_ratio = 1.0
        svc._config.cross_channel_reuse = True
        svc._config.similarity_enabled = True
        svc._config.similarity_min_score = 0.45
        svc._config.similarity_max_candidates = 80
        return svc.try_reuse_scene_file(
            visual_prompt=prompt,
            scene_index=1,
            kind=GenerationKind.IMAGE,
            dest_path=str(dest),
        )
    finally:
        reset_publish_catalog_context(token)


def test_cross_channel_exact_reuse(tmp_path):
    catalog = FakeStudioCatalog()
    _seed_publish_asset(catalog, tmp_path, prompt="neon alley in rain", channel="TECH")
    dest = tmp_path / "out.png"
    assert _reuse_as("COOKING", "neon alley in rain", dest, catalog) is True
    assert dest.read_bytes() == b"png-bytes"


def test_similar_prompt_reuse(tmp_path):
    catalog = FakeStudioCatalog()
    _seed_publish_asset(
        catalog, tmp_path, prompt="cat on rooftop at sunset", channel="TECH"
    )
    dest = tmp_path / "out.png"
    assert _reuse_as("COOKING", "sunset cat sitting on roof", dest, catalog) is True
    assert dest.read_bytes() == b"png-bytes"


def test_dissimilar_prompt_does_not_reuse(tmp_path):
    catalog = FakeStudioCatalog()
    _seed_publish_asset(
        catalog, tmp_path, prompt="cat on rooftop at sunset", channel="TECH"
    )
    dest = tmp_path / "out.png"
    assert _reuse_as("COOKING", "ocean waves at dawn", dest, catalog) is False
    assert not dest.exists()


def test_reuse_ratio_zero_skips_reuse(tmp_path):
    catalog = FakeStudioCatalog()
    _seed_publish_asset(catalog, tmp_path, prompt="prompt", channel="TECH")
    token = set_publish_catalog_context(
        PublishCatalogContext(
            run_id=str(uuid.uuid4()),
            pipeline="shorts",
            profile="shorts_idea",
            aspect_ratio="9:16",
            channel="TECH",
            catalog_enabled=True,
        )
    )
    try:
        svc = PublishReuseService(catalog)  # type: ignore[arg-type]
        svc._config.reuse_ratio = 0.0
        dest = tmp_path / "out.png"
        hit = svc.try_reuse_scene_file(
            visual_prompt="prompt",
            scene_index=1,
            kind=GenerationKind.IMAGE,
            dest_path=str(dest),
        )
        assert hit is False
    finally:
        reset_publish_catalog_context(token)


def test_stale_blob_is_not_reused(tmp_path):
    catalog = FakeStudioCatalog()
    _seed_publish_asset(
        catalog, tmp_path, prompt="neon alley in rain", channel="TECH", integrity="stale"
    )
    dest = tmp_path / "out.png"
    assert _reuse_as("TECH", "neon alley in rain", dest, catalog) is False


def test_sqlite_recomputes_publish_hashes(tmp_path, monkeypatch):
    db_path = tmp_path / "reuse.db"
    monkeypatch.setenv("CLAWUPLOAD_CATALOG_DSN", f"sqlite:///{db_path}")
    reset_studio_catalog_cache()
    cat = SqliteStudioCatalog(f"sqlite:///{db_path}")
    migrate(cat._conn)
    run_id = str(uuid.uuid4())
    cat.publish_runs.create_run(
        PublishRun(
            id=run_id,
            pipeline="shorts",
            profile="shorts_idea",
            topic="t",
            aspect_ratio="9:16",
            channel="TECH",
            status=RunStatus.COMPLETED,
            started_at="now",
        )
    )
    old_hash = "legacy-channel-hash"
    gen_id = str(uuid.uuid4())
    cat.publish_generations.add_generation(
        PublishGeneration(
            id=gen_id,
            run_id=run_id,
            kind=GenerationKind.IMAGE,
            canonical_hash=old_hash,
            source="openrouter",
            prompt_normalized="A cat on a roof",
            model_id="img-model",
            channel="TECH",
        )
    )
    from services.studio_catalog.backends.sqlite.migrate import recompute_publish_canonical_hashes

    recompute_publish_canonical_hashes(cat._conn)
    row = cat.publish_generations.get_generation(gen_id)
    expected = scene_visual_hash(
        visual_prompt="A cat on a roof",
        aspect_ratio="9:16",
        pipeline="shorts",
        profile="shorts_idea",
        model_id="img-model",
    )
    assert row is not None
    assert row.canonical_hash == expected
    assert row.canonical_hash != old_hash
    cat.close()
    reset_studio_catalog_cache()