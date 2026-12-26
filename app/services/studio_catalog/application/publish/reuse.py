from __future__ import annotations

import os
import shutil
import uuid
from datetime import datetime, timezone

from core.config import get_pipelines_config
from services.studio_catalog.application.blobs import persist_to_archive, verify_blob
from services.studio_catalog.application.publish.canonical import scene_visual_hash
from services.studio_catalog.application.publish.context import get_publish_catalog_context
from services.studio_catalog.domain.models import (
    CatalogPublishConfig,
    GenerationKind,
    MediaBlob,
    MediaType,
    PublishGeneration,
    PublishReuseQuery,
)
from services.studio_catalog.ports import StudioCatalogPort


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def load_publish_catalog_config() -> CatalogPublishConfig:
    cfg = get_pipelines_config().get("catalog", {}).get("publish", {})
    return CatalogPublishConfig(
        reuse_ratio=float(cfg.get("reuse_ratio", 0.0)),
        max_reuses_per_asset_per_channel=int(cfg.get("max_reuses_per_asset_per_channel", 100)),
        enabled=bool(cfg.get("enabled", True)),
    )


class PublishReuseService:
    def __init__(self, catalog: StudioCatalogPort):
        self._catalog = catalog
        self._config = load_publish_catalog_config()

    def try_reuse_scene_file(
        self,
        *,
        visual_prompt: str,
        scene_index: int,
        kind: GenerationKind,
        dest_path: str,
        model_id: str | None = None,
    ) -> bool:
        ctx = get_publish_catalog_context()
        if not ctx or not ctx.catalog_enabled or ctx.force_regen or not self._config.enabled:
            return False
        if self._config.reuse_ratio <= 0:
            return False

        canonical = scene_visual_hash(
            visual_prompt=visual_prompt,
            aspect_ratio=ctx.aspect_ratio,
            pipeline=ctx.pipeline,
            profile=ctx.profile,
            channel=ctx.channel,
            niche=ctx.niche,
            model_id=model_id,
        )
        query = PublishReuseQuery(
            canonical_hash=canonical,
            aspect_ratio=ctx.aspect_ratio,
            pipeline=ctx.pipeline,  # type: ignore[arg-type]
            profile=ctx.profile,
            channel=ctx.channel,
            niche=ctx.niche,
            kind=kind,
            allow_reframe=ctx.allow_reframe,
        )
        hit = self._catalog.publish_generations.find_exact_reuse(query)
        if not hit or not hit.blob_id or not hit.blob_path:
            return False
        if ctx.channel and self._catalog.publish_generations.count_reuses_for_channel(
            hit.id, ctx.channel
        ) >= self._config.max_reuses_per_asset_per_channel:
            return False
        blob = self._catalog.blobs.get_blob(hit.blob_id)
        if not blob or not verify_blob(blob.file_path, blob.sha256):
            self._catalog.blobs.set_integrity_status(hit.blob_id, "stale")
            return False

        os.makedirs(os.path.dirname(dest_path) or ".", exist_ok=True)
        shutil.copy2(blob.file_path, dest_path)

        new_gen_id = str(uuid.uuid4())
        reuse_gen = PublishGeneration(
            id=new_gen_id,
            run_id=ctx.run_id,
            kind=kind,
            canonical_hash=canonical,
            source="publish_reuse",
            created_at=_now(),
            scene_index=scene_index,
            reused_from_generation_id=hit.id,
            scope="channel_scoped" if ctx.channel else "niche_scoped",
            channel=ctx.channel,
            niche=ctx.niche,
            prompt_normalized=visual_prompt[:500],
            blob_id=blob.id,
            blob_path=blob.file_path,
        )
        self._catalog.publish_generations.add_generation(reuse_gen)
        self._catalog.publish_reuse_events.record_reuse(
            ctx.run_id, new_gen_id, hit.id, scene_index, "reuse"
        )
        return True

    def ingest_generated_file(
        self,
        *,
        source_path: str,
        visual_prompt: str,
        scene_index: int,
        kind: GenerationKind,
        model_id: str | None = None,
    ) -> None:
        ctx = get_publish_catalog_context()
        if not ctx or not self._config.enabled:
            return
        if not os.path.isfile(source_path):
            return

        media_type = MediaType.IMAGE if kind == GenerationKind.IMAGE else MediaType.VIDEO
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

        canonical = scene_visual_hash(
            visual_prompt=visual_prompt,
            aspect_ratio=ctx.aspect_ratio,
            pipeline=ctx.pipeline,
            profile=ctx.profile,
            channel=ctx.channel,
            niche=ctx.niche,
            model_id=model_id,
        )
        gen_id = str(uuid.uuid4())
        generation = PublishGeneration(
            id=gen_id,
            run_id=ctx.run_id,
            kind=kind,
            canonical_hash=canonical,
            source="openrouter",
            created_at=_now(),
            scene_index=scene_index,
            scope="channel_scoped" if ctx.channel else "niche_scoped",
            channel=ctx.channel,
            niche=ctx.niche,
            prompt_normalized=visual_prompt[:500],
            blob_id=blob_id,
            blob_path=archive_path,
            model_id=model_id,
        )
        self._catalog.publish_generations.add_generation(generation)
        self._catalog.blobs.record_blob_origin(blob_id, "publish", ctx.run_id, gen_id)