from __future__ import annotations

import json
import sqlite3
import uuid

from services.studio_catalog.backends.sqlite.repos._util import utc_now
from services.studio_catalog.application.cinema.reuse_match import generation_eligible_for_reuse
from services.studio_catalog.domain.models import CinemaGeneration, CinemaReuseQuery


class SqliteCinemaGenerations:
    def __init__(self, conn: sqlite3.Connection):
        self._conn = conn

    def add_generation(self, generation: CinemaGeneration) -> None:
        self._conn.execute(
            """
            INSERT INTO cinema_generations (
                id, run_id, universe_id, kind, scene_index, shot_index,
                canonical_hash, source, reused_from_generation_id, reused_blob_id,
                character_id, outfit_preset, payload_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                generation.id,
                generation.run_id,
                generation.universe_id,
                generation.kind,
                generation.scene_index,
                generation.shot_index,
                generation.canonical_hash,
                generation.source,
                generation.reused_from_generation_id,
                generation.reused_blob_id,
                generation.character_id,
                generation.outfit_preset,
                generation.payload_json,
                generation.created_at or utc_now(),
            ),
        )
        self._conn.commit()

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
        self.add_generation(
            CinemaGeneration(
                id=gen_id,
                run_id=run_id,
                universe_id=universe_id,
                kind=kind,
                source="movie_pipeline",
                scene_index=scene_index,
                payload_json=json.dumps(payload),
                created_at=utc_now(),
            )
        )
        return gen_id

    def get_generation(self, generation_id: str) -> CinemaGeneration | None:
        row = self._conn.execute(
            "SELECT * FROM cinema_generations WHERE id = ?",
            (generation_id,),
        ).fetchone()
        return self._row(row) if row else None

    def find_reuse(self, query: CinemaReuseQuery) -> CinemaGeneration | None:
        if not query.universe_id:
            return None
        if query.source_generation_id:
            gen = self.get_generation(query.source_generation_id)
            if not gen:
                return None
            run_row = self._conn.execute(
                "SELECT series_id FROM cinema_runs WHERE id = ?",
                (gen.run_id,),
            ).fetchone()
            series = run_row["series_id"] if run_row else None
            if generation_eligible_for_reuse(gen, query, run_series_id=series):
                return gen
            return None

        rows = self._conn.execute(
            """
            SELECT g.*, r.series_id AS run_series_id
            FROM cinema_generations g
            JOIN cinema_runs r ON r.id = g.run_id
            WHERE g.universe_id = ?
            """,
            (query.universe_id,),
        ).fetchall()
        for row in rows:
            gen = self._row(row)
            series = row["run_series_id"]
            if generation_eligible_for_reuse(gen, query, run_series_id=series):
                return gen
        return None

    def link_blob(self, generation_id: str, blob_id: str, role: str = "primary") -> None:
        self._conn.execute(
            """
            INSERT OR IGNORE INTO cinema_generation_blobs (generation_id, blob_id, role)
            VALUES (?, ?, ?)
            """,
            (generation_id, blob_id, role),
        )
        self._conn.commit()

    def list_for_run(self, run_id: str) -> list[CinemaGeneration]:
        rows = self._conn.execute(
            "SELECT * FROM cinema_generations WHERE run_id = ? ORDER BY created_at",
            (run_id,),
        ).fetchall()
        return [self._row(r) for r in rows]

    def count_all(self) -> int:
        row = self._conn.execute("SELECT COUNT(*) FROM cinema_generations").fetchone()
        return int(row[0]) if row else 0

    @staticmethod
    def _row(row: sqlite3.Row) -> CinemaGeneration:
        return CinemaGeneration(
            id=row["id"],
            run_id=row["run_id"],
            universe_id=row["universe_id"],
            kind=row["kind"],
            source=row["source"],
            created_at=row["created_at"],
            scene_index=row["scene_index"],
            shot_index=row["shot_index"],
            canonical_hash=row["canonical_hash"],
            reused_from_generation_id=row["reused_from_generation_id"],
            reused_blob_id=row["reused_blob_id"],
            character_id=row["character_id"],
            outfit_preset=row["outfit_preset"],
            payload_json=row["payload_json"],
        )