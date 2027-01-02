from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone

from services.studio_catalog.domain.models import (
    CatalogTableCounts,
    CinemaGeneration,
    CinemaRun,
    CinemaSeries,
    CinemaUniverse,
    VerticalBlobBridgeAudit,
    MediaBlob,
    PublishGeneration,
    PublishRun,
    CinemaReuseQuery,
    PublishReuseQuery,
)
from services.studio_catalog.application.cinema.reuse_match import generation_eligible_for_reuse
from services.studio_catalog.ports import StudioCatalogPort


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class _FakeCinemaUniverses:
    def __init__(self, store: dict[str, CinemaUniverse]) -> None:
        self._store = store

    def upsert(self, universe: CinemaUniverse) -> None:
        self._store[universe.id] = universe

    def get(self, universe_id: str) -> CinemaUniverse | None:
        return self._store.get(universe_id)


class _FakeCinemaSeries:
    def __init__(self, store: dict[str, CinemaSeries]) -> None:
        self._store = store

    def upsert(self, series: CinemaSeries) -> None:
        self._store[series.id] = series


class _FakeCinemaRuns:
    def __init__(self, store: dict[str, CinemaRun]) -> None:
        self._store = store

    def create_run(self, run: CinemaRun) -> None:
        self._store[run.id] = run

    def update_run(self, run: CinemaRun) -> None:
        self._store[run.id] = run

    def get_run(self, run_id: str) -> CinemaRun | None:
        return self._store.get(run_id)


class _FakeCinemaGenerations:
    def __init__(self, gens: list[CinemaGeneration], runs: _FakeCinemaRuns) -> None:
        self._gens = gens
        self._runs = runs

    def add_generation(self, generation: CinemaGeneration) -> None:
        self._gens.append(generation)

    def add_planning_artifact(
        self,
        *,
        run_id: str,
        universe_id: str,
        kind: str,
        payload: dict,
        scene_index: int | None = None,
    ) -> str:
        gen_id = str(uuid.uuid4())
        self._gens.append(
            CinemaGeneration(
                id=gen_id,
                run_id=run_id,
                universe_id=universe_id,
                kind=kind,
                source="movie_pipeline",
                scene_index=scene_index,
                payload_json=json.dumps(payload),
                created_at=_now(),
            )
        )
        return gen_id

    def list_for_run(self, run_id: str) -> list[CinemaGeneration]:
        return [g for g in self._gens if g.run_id == run_id]

    def get_generation(self, generation_id: str) -> CinemaGeneration | None:
        for g in self._gens:
            if g.id == generation_id:
                return g
        return None

    def find_reuse(self, query: CinemaReuseQuery) -> CinemaGeneration | None:
        if not query.universe_id:
            return None
        if query.source_generation_id:
            gen = self.get_generation(query.source_generation_id)
            if not gen:
                return None
            run = self._runs.get_run(gen.run_id)
            series = run.series_id if run else None
            if generation_eligible_for_reuse(gen, query, run_series_id=series):
                return gen
            return None
        for gen in self._gens:
            if gen.universe_id != query.universe_id:
                continue
            run = self._runs.get_run(gen.run_id)
            series = run.series_id if run else None
            if generation_eligible_for_reuse(gen, query, run_series_id=series):
                return gen
        return None

    def link_blob(self, generation_id: str, blob_id: str, role: str = "primary") -> None:
        for g in self._gens:
            if g.id == generation_id:
                g.reused_blob_id = blob_id
                return


class _FakeVerticalBlobBridge:
    def __init__(self, records: list[VerticalBlobBridgeAudit]) -> None:
        self._records = records

    def record_use(self, record: VerticalBlobBridgeAudit) -> None:
        self._records.append(record)

    def list_for_run(self, consumer_run_id: str) -> list[VerticalBlobBridgeAudit]:
        return [r for r in self._records if r.consumer_run_id == consumer_run_id]


class FakeStudioCatalog:
    """In-memory StudioCatalogPort for policy/unit tests without SQL."""

    def __init__(self) -> None:
        self.runs: dict[str, PublishRun] = {}
        self.generations: list[PublishGeneration] = []
        self._blob_store: dict[str, MediaBlob] = {}
        self.reuse_events: list[tuple] = []
        self._cinema_universes: dict[str, CinemaUniverse] = {}
        self._cinema_series: dict[str, CinemaSeries] = {}
        self._cinema_runs: dict[str, CinemaRun] = {}
        self._cinema_generations: list[CinemaGeneration] = []
        self._vertical_blob_bridge: list[VerticalBlobBridgeAudit] = []
        self.cinema_universes = _FakeCinemaUniverses(self._cinema_universes)
        self.cinema_series = _FakeCinemaSeries(self._cinema_series)
        self.cinema_runs = _FakeCinemaRuns(self._cinema_runs)
        self.cinema_generations = _FakeCinemaGenerations(
            self._cinema_generations, self.cinema_runs
        )
        self.vertical_blob_bridge = _FakeVerticalBlobBridge(self._vertical_blob_bridge)

    @property
    def publish_runs(self) -> FakeStudioCatalog:
        return self

    @property
    def publish_generations(self) -> FakeStudioCatalog:
        return self

    @property
    def blobs(self) -> FakeStudioCatalog:
        return self

    @property
    def publish_reuse_events(self) -> FakeStudioCatalog:
        return self

    def migrate(self) -> None:
        return None

    def table_counts(self) -> CatalogTableCounts:
        return CatalogTableCounts(
            publish_runs=len(self.runs),
            publish_generations=len(self.generations),
            media_blobs=len(self._blob_store),
            cinema_universes=len(self._cinema_universes),
            cinema_runs=len(self._cinema_runs),
            cinema_generations=len(self._cinema_generations),
        )

    def publish_stats(self, *, channel: str | None = None) -> dict[str, int]:
        ch = (channel or "").strip().upper()
        if not ch:
            c = self.table_counts()
            return {
                "publish_runs": c.publish_runs,
                "generations": c.publish_generations,
                "blobs": c.media_blobs,
            }
        run_ids = {rid for rid, r in self.runs.items() if (r.channel or "").strip().upper() == ch}
        gens = [g for g in self.generations if g.run_id in run_ids]
        blob_ids = {g.blob_id for g in gens if g.blob_id}
        return {
            "publish_runs": len(run_ids),
            "generations": len(gens),
            "blobs": len(blob_ids),
        }

    def cinema_stats(self, *, universe_ids: list[str] | None = None) -> dict[str, int]:
        if universe_ids is None:
            c = self.table_counts()
            return {
                "cinema_universes": c.cinema_universes,
                "cinema_runs": c.cinema_runs,
                "cinema_generations": c.cinema_generations,
            }
        allowed = set(universe_ids)
        if not allowed:
            return {"cinema_universes": 0, "cinema_runs": 0, "cinema_generations": 0}
        return {
            "cinema_universes": sum(1 for uid in self._cinema_universes if uid in allowed),
            "cinema_runs": sum(1 for r in self._cinema_runs.values() if r.universe_id in allowed),
            "cinema_generations": sum(1 for g in self._cinema_generations if g.universe_id in allowed),
        }

    def create_run(self, run: PublishRun) -> None:
        self.runs[run.id] = run

    def update_run(self, run: PublishRun) -> None:
        self.runs[run.id] = run

    def get_run(self, run_id: str) -> PublishRun | None:
        return self.runs.get(run_id)

    def add_generation(self, generation: PublishGeneration) -> None:
        self.generations.append(generation)

    def get_generation(self, generation_id: str) -> PublishGeneration | None:
        for g in self.generations:
            if g.id == generation_id:
                return g
        return None

    def _blob_ok(self, generation: PublishGeneration) -> bool:
        if not generation.blob_id:
            return False
        blob = self._blob_store.get(generation.blob_id)
        return bool(blob and blob.integrity_status == "ok")

    def find_exact_reuse(self, query: PublishReuseQuery) -> PublishGeneration | None:
        for g in reversed(self.generations):
            if g.canonical_hash != query.canonical_hash or g.kind != query.kind:
                continue
            if not self._blob_ok(g):
                continue
            parent = self.runs.get(g.run_id)
            if parent and (parent.pipeline != query.pipeline or parent.profile != query.profile):
                continue
            if (
                query.channel
                and not query.allow_cross_channel
                and g.channel not in (query.channel, None)
                and g.scope != "generic_broll"
            ):
                continue
            if (
                query.niche
                and not query.allow_cross_channel
                and g.niche not in (query.niche, None)
                and g.scope != "generic_broll"
            ):
                continue
            if not query.allow_reframe:
                if parent and parent.aspect_ratio != query.aspect_ratio:
                    continue
            return g
        return None

    def find_similar_reuse(self, query: PublishReuseQuery, *, limit: int) -> PublishGeneration | None:
        from services.studio_catalog.application.publish.similarity import prompt_similarity

        needle = query.prompt_normalized or ""
        best: PublishGeneration | None = None
        best_score = 0.0
        scanned = 0
        for g in reversed(self.generations):
            if scanned >= limit:
                break
            if g.kind != query.kind or not g.prompt_normalized or not self._blob_ok(g):
                continue
            parent = self.runs.get(g.run_id)
            if parent and (parent.pipeline != query.pipeline or parent.profile != query.profile):
                continue
            if (
                query.channel
                and not query.allow_cross_channel
                and g.channel not in (query.channel, None)
                and g.scope != "generic_broll"
            ):
                continue
            if not query.allow_reframe and parent and parent.aspect_ratio != query.aspect_ratio:
                continue
            scanned += 1
            score = prompt_similarity(needle, g.prompt_normalized)
            if score > best_score:
                best_score = score
                best = g
        if best is None or best_score < query.similarity_min_score:
            return None
        return best

    def count_reuses_for_channel(self, generation_id: str, channel: str | None) -> int:
        return sum(1 for e in self.reuse_events if e[2] == generation_id)

    def count_reuses_global(self, generation_id: str) -> int:
        return sum(1 for e in self.reuse_events if e[2] == generation_id)

    def upsert_blob(self, blob: MediaBlob) -> None:
        self._blob_store[blob.id] = blob
        for existing in self._blob_store.values():
            if existing.sha256 == blob.sha256:
                self._blob_store[existing.id] = blob
                return

    def get_blob(self, blob_id: str) -> MediaBlob | None:
        return self._blob_store.get(blob_id)

    def get_blob_by_sha256(self, sha256: str) -> MediaBlob | None:
        for b in self._blob_store.values():
            if b.sha256 == sha256:
                return b
        return None

    def set_integrity_status(self, blob_id: str, status: str) -> None:
        if blob_id in self._blob_store:
            self._blob_store[blob_id].integrity_status = status

    def link_generation_blob(self, generation_id: str, blob_id: str, role: str) -> None:
        for g in self.generations:
            if g.id == generation_id:
                g.blob_id = blob_id
                blob = self._blob_store.get(blob_id)
                if blob:
                    g.blob_path = blob.file_path
                return

    def record_blob_origin(
        self,
        blob_id: str,
        origin_vertical: str,
        origin_run_id: str,
        origin_generation_id: str | None,
    ) -> None:
        return None

    def record_reuse(
        self,
        consumer_run_id: str,
        consumer_generation_id: str,
        source_generation_id: str,
        scene_index: int | None,
        usage_role: str,
    ) -> None:
        self.reuse_events.append(
            (consumer_run_id, consumer_generation_id, source_generation_id, scene_index, usage_role)
        )


def as_port(fake: FakeStudioCatalog) -> StudioCatalogPort:
    return fake  # type: ignore[return-value]