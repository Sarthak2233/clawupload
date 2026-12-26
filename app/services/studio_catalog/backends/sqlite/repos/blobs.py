from __future__ import annotations

import sqlite3

from services.studio_catalog.backends.sqlite.repos._util import utc_now
from services.studio_catalog.domain.models import MediaBlob, MediaType


class SqliteBlobs:
    def __init__(self, conn: sqlite3.Connection):
        self._conn = conn

    def upsert_blob(self, blob: MediaBlob) -> None:
        self._conn.execute(
            """
            INSERT INTO media_blobs (
                id, sha256, file_path, media_type, byte_size, duration_sec,
                width, height, integrity_status, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(sha256) DO UPDATE SET
                file_path = excluded.file_path,
                integrity_status = excluded.integrity_status
            """,
            (
                blob.id,
                blob.sha256,
                blob.file_path,
                blob.media_type.value,
                blob.byte_size,
                blob.duration_sec,
                blob.width,
                blob.height,
                blob.integrity_status,
                blob.created_at or utc_now(),
            ),
        )
        self._conn.commit()

    def get_blob(self, blob_id: str) -> MediaBlob | None:
        row = self._conn.execute(
            "SELECT * FROM media_blobs WHERE id = ?", (blob_id,)
        ).fetchone()
        if not row:
            return None
        return self._row_blob(row)

    def get_blob_by_sha256(self, sha256: str) -> MediaBlob | None:
        row = self._conn.execute(
            "SELECT * FROM media_blobs WHERE sha256 = ?", (sha256,)
        ).fetchone()
        if not row:
            return None
        return self._row_blob(row)

    def set_integrity_status(self, blob_id: str, status: str) -> None:
        self._conn.execute(
            "UPDATE media_blobs SET integrity_status = ? WHERE id = ?",
            (status, blob_id),
        )
        self._conn.commit()

    def link_generation_blob(self, generation_id: str, blob_id: str, role: str) -> None:
        self._conn.execute(
            """
            INSERT OR IGNORE INTO publish_generation_blobs
            (generation_id, blob_id, role) VALUES (?, ?, ?)
            """,
            (generation_id, blob_id, role),
        )
        self._conn.commit()

    def record_blob_origin(
        self,
        blob_id: str,
        origin_vertical: str,
        origin_run_id: str,
        origin_generation_id: str | None,
    ) -> None:
        self._conn.execute(
            """
            INSERT OR IGNORE INTO blob_origin
            (blob_id, origin_vertical, origin_run_id, origin_generation_id, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (blob_id, origin_vertical, origin_run_id, origin_generation_id, utc_now()),
        )
        self._conn.commit()

    def count_all(self) -> int:
        row = self._conn.execute("SELECT COUNT(*) FROM media_blobs").fetchone()
        return int(row[0]) if row else 0

    @staticmethod
    def _row_blob(row: sqlite3.Row) -> MediaBlob:
        return MediaBlob(
            id=row["id"],
            sha256=row["sha256"],
            file_path=row["file_path"],
            media_type=MediaType(row["media_type"]),
            byte_size=row["byte_size"],
            duration_sec=row["duration_sec"],
            width=row["width"],
            height=row["height"],
            integrity_status=row["integrity_status"],
            created_at=row["created_at"],
        )