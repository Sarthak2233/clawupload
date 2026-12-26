from __future__ import annotations

import sqlite3
import uuid

from services.studio_catalog.backends.sqlite.repos._util import utc_now


class SqlitePublishReuseEvents:
    def __init__(self, conn: sqlite3.Connection):
        self._conn = conn

    def record_reuse(
        self,
        consumer_run_id: str,
        consumer_generation_id: str,
        source_generation_id: str,
        scene_index: int | None,
        usage_role: str,
    ) -> None:
        self._conn.execute(
            """
            INSERT INTO publish_reuse_events (
                id, consumer_run_id, consumer_generation_id,
                source_generation_id, scene_index, usage_role, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                str(uuid.uuid4()),
                consumer_run_id,
                consumer_generation_id,
                source_generation_id,
                scene_index,
                usage_role,
                utc_now(),
            ),
        )
        self._conn.commit()