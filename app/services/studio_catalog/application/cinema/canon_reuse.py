from __future__ import annotations

import os
import shutil
import uuid
from datetime import datetime, timezone

from core.config import get_pipelines_config
from core.logger import get_logger
from services.studio_catalog.application.blobs import persist_to_archive, verify_blob
from services.studio_catalog.domain.models import (
    CatalogCinemaConfig,
    CinemaGeneration,
    CinemaReuseQuery,
    MediaBlob,
    MediaType,
)
from services.studio_catalog.ports import StudioCatalogPort

logger = get_logger(__name__)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def load_cinema_catalog_config() -> CatalogCinemaConfig:
    cfg = get_pipelines_config().get("catalog", {}).get("cinema", {})
    return CatalogCinemaConfig(
        enabled=bool(cfg.get("enabled", True)),
        mode=cfg.get("mode", "cinema_only"),
        allow_reuse_within_universe=bool(cfg.get("allow_reuse_within_universe", True)),
        require_character_match=bool(cfg.get("require_character_match", True)),
        require_outfit_match=bool(cfg.get("require_outfit_match", True)),
    )


class CinemaCanonReuseService:
    """Vertical-local cinema reuse: queries cinema_generations only (never publish_*)."""

    def __init__(self, catalog: StudioCatalogPort):
        self._catalog = catalog
        self._config = load_cinema_catalog_config()

    def try_reuse_shot_file(
        self,
        *,
        query: CinemaReuseQuery,
        consumer_run_id: str,
        dest_path: str,
        scene_index: int | None = None,
        shot_index: int | None = None,
    ) -> bool:
        if not self._config.enabled or not self._config.allow_reuse_within_universe:
            return False
        if not query.universe_id:
            return False
        if self._config.mode == "cinema_only" and query.source_generation_id is None:
            if query.usage_role == "flashback":
                return False

        hit = self._catalog.cinema_generations.find_reuse(query)
        if not hit or not hit.reused_blob_id:
            return False

        blob = self._catalog.blobs.get_blob(hit.reused_blob_id)
        if not blob or not verify_blob(blob.file_path, blob.sha256):
            if blob:
                self._catalog.blobs.set_integrity_status(hit.reused_blob_id, "stale")
            return False

        os.makedirs(os.path.dirname(dest_path) or ".", exist_ok=True)
        shutil.copy2(blob.file_path, dest_path)

        new_id = str(uuid.uuid4())
        self._catalog.cinema_generations.add_generation(
            CinemaGeneration(
                id=new_id,
                run_id=consumer_run_id,
                universe_id=query.universe_id,
                kind=query.kind,
                source="cinema_reuse",
                created_at=_now(),
                scene_index=scene_index,
                shot_index=shot_index,
                canonical_hash=hit.canonical_hash,
                reused_from_generation_id=hit.id,
                reused_blob_id=blob.id,
                character_id=hit.character_id,
                outfit_preset=hit.outfit_preset,
            )
        )
        logger.info(
            "Cinema reuse %s -> run %s (universe=%s)",
            hit.id[:8],
            consumer_run_id[:8],
            query.universe_id,
        )
        return True

    def ingest_new_shot(
        self,
        *,
        source_path: str,
        run_id: str,
        universe_id: str,
        canonical_hash: str,
        kind: str = "image",
        character_id: str | None = None,
        outfit_preset: str | None = None,
        scene_index: int | None = None,
        shot_index: int | None = None,
    ) -> str | None:
        if not self._config.enabled or not os.path.isfile(source_path):
            return None

        media_type = MediaType.VIDEO if kind == "video_clip" else MediaType.IMAGE
        sha, archive_path, size = persist_to_archive(source_path, media_type.value)
        existing = self._catalog.blobs.get_blob_by_sha256(sha)
        blob_id = existing.id if existing else str(uuid.uuid4())
        blob = MediaBlob(
            id=blob_id,
            sha256=sha,
            file_path=archive_path,
            media_type=media_type,
            byte_size=size,
            created_at=_now(),
        )
        self._catalog.blobs.upsert_blob(blob)
        self._catalog.blobs.record_blob_origin(blob_id, "cinema", run_id, None)

        gen_id = str(uuid.uuid4())
        self._catalog.cinema_generations.add_generation(
            CinemaGeneration(
                id=gen_id,
                run_id=run_id,
                universe_id=universe_id,
                kind=kind,
                source="openrouter",
                created_at=_now(),
                scene_index=scene_index,
                shot_index=shot_index,
                canonical_hash=canonical_hash,
                reused_blob_id=blob_id,
                character_id=character_id,
                outfit_preset=outfit_preset,
            )
        )
        self._catalog.cinema_generations.link_blob(gen_id, blob_id, "primary")
        return gen_id
