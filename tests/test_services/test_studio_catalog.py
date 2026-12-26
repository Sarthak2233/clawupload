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
    assert version == 2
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