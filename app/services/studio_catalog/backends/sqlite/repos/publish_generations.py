from __future__ import annotations

import sqlite3

from services.studio_catalog.backends.sqlite.repos._util import utc_now
from services.studio_catalog.domain.models import (
    GenerationKind,
    PublishGeneration,
    PublishReuseQuery,
)


class SqlitePublishGenerations:
    def __init__(self, conn: sqlite3.Connection):
        self._conn = conn

    def add_generation(self, generation: PublishGeneration) -> None:
        self._conn.execute(
            """
            INSERT INTO publish_generations (
                id, run_id, kind, scene_index, canonical_hash, source,
                reused_from_generation_id, scope, channel, niche, mood,
                tags_json, prompt_normalized, payload_json, model_id, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                generation.id,
                generation.run_id,
                generation.kind.value,
                generation.scene_index,
                generation.canonical_hash,
                generation.source,
                generation.reused_from_generation_id,
                generation.scope,
                generation.channel,
                generation.niche,
                generation.mood,
                generation.tags_json,
                generation.prompt_normalized,
                generation.payload_json,
                generation.model_id,
                generation.created_at or utc_now(),
            ),
        )
        if generation.blob_id:
            self._conn.execute(
                """
                INSERT OR IGNORE INTO publish_generation_blobs
                (generation_id, blob_id, role) VALUES (?, ?, 'primary')
                """,
                (generation.id, generation.blob_id),
            )
        self._conn.commit()

    def get_generation(self, generation_id: str) -> PublishGeneration | None:
        row = self._conn.execute(
            """
            SELECT g.*, b.id AS blob_id, b.file_path AS blob_path
            FROM publish_generations g
            LEFT JOIN publish_generation_blobs gb ON gb.generation_id = g.id AND gb.role = 'primary'
            LEFT JOIN media_blobs b ON b.id = gb.blob_id
            WHERE g.id = ?
            """,
            (generation_id,),
        ).fetchone()
        if not row:
            return None
        return self._row_to_gen(row)

    def find_exact_reuse(self, query: PublishReuseQuery) -> PublishGeneration | None:
        sql = """
            SELECT g.*, b.id AS blob_id, b.file_path AS blob_path, b.integrity_status,
                   r.aspect_ratio AS run_aspect_ratio
            FROM publish_generations g
            JOIN publish_runs r ON r.id = g.run_id
            JOIN publish_generation_blobs gb ON gb.generation_id = g.id
            JOIN media_blobs b ON b.id = gb.blob_id
            WHERE g.canonical_hash = ?
              AND g.kind = ?
              AND b.integrity_status = 'ok'
        """
        params: list = [query.canonical_hash, query.kind.value]
        sql += " AND r.pipeline = ? AND r.profile = ?"
        params.extend([query.pipeline, query.profile])
        if query.channel and not query.allow_cross_channel:
            sql += " AND (g.channel = ? OR g.scope = 'generic_broll')"
            params.append(query.channel)
        if query.niche and not query.allow_cross_channel:
            sql += " AND (g.niche = ? OR g.scope = 'generic_broll')"
            params.append(query.niche)
        if not query.allow_reframe:
            sql += " AND r.aspect_ratio = ?"
            params.append(query.aspect_ratio)
        sql += " ORDER BY g.created_at DESC LIMIT 1"
        row = self._conn.execute(sql, params).fetchone()
        if not row:
            return None
        return self._row_to_gen(row)

    def find_similar_reuse(self, query: PublishReuseQuery, *, limit: int) -> PublishGeneration | None:
        from services.studio_catalog.application.publish.similarity import prompt_similarity

        sql = """
            SELECT g.*, b.id AS blob_id, b.file_path AS blob_path, b.integrity_status,
                   r.aspect_ratio AS run_aspect_ratio
            FROM publish_generations g
            JOIN publish_runs r ON r.id = g.run_id
            JOIN publish_generation_blobs gb ON gb.generation_id = g.id
            JOIN media_blobs b ON b.id = gb.blob_id
            WHERE g.kind = ?
              AND b.integrity_status = 'ok'
              AND r.pipeline = ?
              AND r.profile = ?
              AND g.prompt_normalized IS NOT NULL
        """
        params: list = [query.kind.value, query.pipeline, query.profile]
        if query.channel and not query.allow_cross_channel:
            sql += " AND (g.channel = ? OR g.scope = 'generic_broll')"
            params.append(query.channel)
        if not query.allow_reframe:
            sql += " AND r.aspect_ratio = ?"
            params.append(query.aspect_ratio)
        sql += " ORDER BY g.created_at DESC LIMIT ?"
        params.append(int(limit))
        rows = self._conn.execute(sql, params).fetchall()
        needle = query.prompt_normalized or ""
        best: PublishGeneration | None = None
        best_score = 0.0
        for row in rows:
            gen = self._row_to_gen(row)
            score = prompt_similarity(needle, gen.prompt_normalized or "")
            if score > best_score:
                best_score = score
                best = gen
        if best is None or best_score < query.similarity_min_score:
            return None
        return best

    def count_reuses_for_channel(self, generation_id: str, channel: str | None) -> int:
        if not channel:
            return 0
        row = self._conn.execute(
            """
            SELECT COUNT(*) AS c FROM publish_reuse_events e
            JOIN publish_generations g ON g.id = e.source_generation_id
            WHERE e.source_generation_id = ? AND g.channel = ?
            """,
            (generation_id, channel),
        ).fetchone()
        return int(row["c"]) if row else 0

    def count_reuses_global(self, generation_id: str) -> int:
        row = self._conn.execute(
            """
            SELECT COUNT(*) AS c FROM publish_reuse_events
            WHERE source_generation_id = ?
            """,
            (generation_id,),
        ).fetchone()
        return int(row["c"]) if row else 0

    def count_all(self) -> int:
        row = self._conn.execute("SELECT COUNT(*) FROM publish_generations").fetchone()
        return int(row[0]) if row else 0

    @staticmethod
    def _row_to_gen(row: sqlite3.Row) -> PublishGeneration:
        return PublishGeneration(
            id=row["id"],
            run_id=row["run_id"],
            kind=GenerationKind(row["kind"]),
            canonical_hash=row["canonical_hash"],
            source=row["source"],
            created_at=row["created_at"],
            scene_index=row["scene_index"],
            reused_from_generation_id=row["reused_from_generation_id"],
            scope=row["scope"],
            channel=row["channel"],
            niche=row["niche"],
            mood=row["mood"],
            tags_json=row["tags_json"],
            prompt_normalized=row["prompt_normalized"],
            payload_json=row["payload_json"],
            model_id=row["model_id"],
            blob_id=row["blob_id"],
            blob_path=row["blob_path"],
        )