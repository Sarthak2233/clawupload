from __future__ import annotations

import sqlite3

from services.studio_catalog.backends.sqlite.repos._util import utc_now
from services.studio_catalog.domain.models import CinemaUniverse


class SqliteCinemaUniverses:
    def __init__(self, conn: sqlite3.Connection):
        self._conn = conn

    def upsert(self, universe: CinemaUniverse) -> None:
        self._conn.execute(
            """
            INSERT INTO cinema_universes (
                id, display_name, root_path, default_aspect_ratio,
                yaml_revision, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                display_name=excluded.display_name,
                root_path=excluded.root_path,
                default_aspect_ratio=excluded.default_aspect_ratio,
                yaml_revision=excluded.yaml_revision,
                updated_at=excluded.updated_at
            """,
            (
                universe.id,
                universe.display_name,
                universe.root_path,
                universe.default_aspect_ratio,
                universe.yaml_revision,
                universe.created_at or utc_now(),
                universe.updated_at or utc_now(),
            ),
        )
        self._conn.commit()

    def get(self, universe_id: str) -> CinemaUniverse | None:
        row = self._conn.execute(
            "SELECT * FROM cinema_universes WHERE id = ?", (universe_id,)
        ).fetchone()
        if not row:
            return None
        return CinemaUniverse(
            id=row["id"],
            display_name=row["display_name"],
            root_path=row["root_path"],
            default_aspect_ratio=row["default_aspect_ratio"],
            yaml_revision=row["yaml_revision"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def count_all(self) -> int:
        row = self._conn.execute("SELECT COUNT(*) FROM cinema_universes").fetchone()
        return int(row[0]) if row else 0