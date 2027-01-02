from __future__ import annotations

import sqlite3

from services.studio_catalog.backends.sqlite.repos._util import utc_now
from services.studio_catalog.domain.models import CinemaSeries


class SqliteCinemaSeries:
    def __init__(self, conn: sqlite3.Connection):
        self._conn = conn

    def upsert(self, series: CinemaSeries) -> None:
        self._conn.execute(
            """
            INSERT INTO cinema_series (id, universe_id, display_name, config_path, created_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                display_name=excluded.display_name,
                config_path=excluded.config_path
            """,
            (
                series.id,
                series.universe_id,
                series.display_name,
                series.config_path,
                series.created_at or utc_now(),
            ),
        )
        self._conn.commit()