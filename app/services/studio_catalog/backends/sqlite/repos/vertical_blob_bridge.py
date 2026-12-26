from __future__ import annotations

import sqlite3

from services.studio_catalog.backends.sqlite.repos._util import utc_now
from services.studio_catalog.domain.models import VerticalBlobBridgeAudit


class SqliteVerticalBlobBridge:
    def __init__(self, conn: sqlite3.Connection):
        self._conn = conn

    def record_use(self, record: VerticalBlobBridgeAudit) -> None:
        self._conn.execute(
            """
            INSERT INTO vertical_blob_bridge_audit (
                id, blob_id, source_vertical, source_generation_id,
                consumer_vertical, consumer_run_id, consumer_generation_id,
                usage_role, policy_flag, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                record.id,
                record.blob_id,
                record.source_vertical,
                record.source_generation_id,
                record.consumer_vertical,
                record.consumer_run_id,
                record.consumer_generation_id,
                record.usage_role,
                record.policy_flag,
                record.created_at or utc_now(),
            ),
        )
        self._conn.commit()

    def list_for_run(self, consumer_run_id: str) -> list[VerticalBlobBridgeAudit]:
        rows = self._conn.execute(
            "SELECT * FROM vertical_blob_bridge_audit WHERE consumer_run_id = ?",
            (consumer_run_id,),
        ).fetchall()
        return [
            VerticalBlobBridgeAudit(
                id=r["id"],
                blob_id=r["blob_id"],
                source_vertical=r["source_vertical"],
                source_generation_id=r["source_generation_id"],
                consumer_vertical=r["consumer_vertical"],
                consumer_run_id=r["consumer_run_id"],
                consumer_generation_id=r["consumer_generation_id"],
                usage_role=r["usage_role"],
                policy_flag=r["policy_flag"],
                created_at=r["created_at"],
            )
            for r in rows
        ]