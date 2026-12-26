from __future__ import annotations

from typing import Protocol

from services.studio_catalog.domain.models import (
    CatalogTableCounts,
    CinemaGeneration,
    CinemaReuseQuery,
    CinemaRun,
    CinemaSeries,
    CinemaUniverse,
    VerticalBlobBridgeAudit,
    MediaBlob,
    PublishGeneration,
    PublishRun,
    PublishReuseQuery,
)


class PublishRunRepository(Protocol):
    def create_run(self, run: PublishRun) -> None: ...
    def update_run(self, run: PublishRun) -> None: ...
    def get_run(self, run_id: str) -> PublishRun | None: ...


class PublishGenerationRepository(Protocol):
    def add_generation(self, generation: PublishGeneration) -> None: ...
    def get_generation(self, generation_id: str) -> PublishGeneration | None: ...
    def find_exact_reuse(self, query: PublishReuseQuery) -> PublishGeneration | None: ...
    def count_reuses_for_channel(self, generation_id: str, channel: str | None) -> int: ...


class BlobRepository(Protocol):
    def upsert_blob(self, blob: MediaBlob) -> None: ...
    def get_blob(self, blob_id: str) -> MediaBlob | None: ...
    def get_blob_by_sha256(self, sha256: str) -> MediaBlob | None: ...
    def set_integrity_status(self, blob_id: str, status: str) -> None: ...
    def link_generation_blob(self, generation_id: str, blob_id: str, role: str) -> None: ...
    def record_blob_origin(
        self,
        blob_id: str,
        origin_vertical: str,
        origin_run_id: str,
        origin_generation_id: str | None,
    ) -> None: ...


class PublishReuseEventRepository(Protocol):
    def record_reuse(
        self,
        consumer_run_id: str,
        consumer_generation_id: str,
        source_generation_id: str,
        scene_index: int | None,
        usage_role: str,
    ) -> None: ...


class CinemaUniverseRepository(Protocol):
    def upsert(self, universe: CinemaUniverse) -> None: ...
    def get(self, universe_id: str) -> CinemaUniverse | None: ...


class CinemaSeriesRepository(Protocol):
    def upsert(self, series: CinemaSeries) -> None: ...


class CinemaRunRepository(Protocol):
    def create_run(self, run: CinemaRun) -> None: ...
    def update_run(self, run: CinemaRun) -> None: ...
    def get_run(self, run_id: str) -> CinemaRun | None: ...


class CinemaGenerationRepository(Protocol):
    def add_generation(self, generation: CinemaGeneration) -> None: ...

    def add_planning_artifact(
        self,
        *,
        run_id: str,
        universe_id: str,
        kind: str,
        payload: dict,
        scene_index: int | None = None,
    ) -> str: ...

    def list_for_run(self, run_id: str) -> list[CinemaGeneration]: ...

    def get_generation(self, generation_id: str) -> CinemaGeneration | None: ...

    def find_reuse(self, query: CinemaReuseQuery) -> CinemaGeneration | None: ...

    def link_blob(self, generation_id: str, blob_id: str, role: str = "primary") -> None: ...


class VerticalBlobBridgeRepository(Protocol):
    def record_use(self, record: VerticalBlobBridgeAudit) -> None: ...

    def list_for_run(self, consumer_run_id: str) -> list[VerticalBlobBridgeAudit]: ...


class StudioCatalogPort(Protocol):
    publish_runs: PublishRunRepository
    publish_generations: PublishGenerationRepository
    blobs: BlobRepository
    publish_reuse_events: PublishReuseEventRepository
    cinema_universes: CinemaUniverseRepository
    cinema_series: CinemaSeriesRepository
    cinema_runs: CinemaRunRepository
    cinema_generations: CinemaGenerationRepository
    vertical_blob_bridge: VerticalBlobBridgeRepository

    def migrate(self) -> None: ...

    def table_counts(self) -> CatalogTableCounts: ...