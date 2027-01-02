from __future__ import annotations

import sqlite3

from services.studio_catalog.backends.sqlite.repos._util import utc_now
from services.studio_catalog.domain.models import PublishRun, RunStatus


class SqlitePublishRuns:
    def __init__(self, conn: sqlite3.Connection):
        self._conn = conn

    def create_run(self, run: PublishRun) -> None:
        self._conn.execute(
            """
            INSERT INTO publish_runs (
                id, pipeline, profile, channel, niche, topic, aspect_ratio,
                status, youtube_video_id, started_at, completed_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                run.id,
                run.pipeline,
                run.profile,
                run.channel,
                run.niche,
                run.topic,
                run.aspect_ratio,
                run.status.value,
                run.youtube_video_id,
                run.started_at or utc_now(),
                run.completed_at,
            ),
        )
        self._conn.commit()

    def update_run(self, run: PublishRun) -> None:
        self._conn.execute(
            """
            UPDATE publish_runs SET
                status = ?, youtube_video_id = ?, completed_at = ?
            WHERE id = ?
            """,
            (run.status.value, run.youtube_video_id, run.completed_at, run.id),
        )
        self._conn.commit()

    def get_run(self, run_id: str) -> PublishRun | None:
        row = self._conn.execute(
            "SELECT * FROM publish_runs WHERE id = ?", (run_id,)
        ).fetchone()
        if not row:
            return None
        return PublishRun(
            id=row["id"],
            pipeline=row["pipeline"],
            profile=row["profile"],
            channel=row["channel"],
            niche=row["niche"],
            topic=row["topic"],
            aspect_ratio=row["aspect_ratio"],
            status=RunStatus(row["status"]),
            youtube_video_id=row["youtube_video_id"],
            started_at=row["started_at"],
            completed_at=row["completed_at"],
        )

    def count_all(self) -> int:
        row = self._conn.execute("SELECT COUNT(*) FROM publish_runs").fetchone()
        return int(row[0]) if row else 0