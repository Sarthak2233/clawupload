from __future__ import annotations

import sqlite3

from services.studio_catalog.backends.sqlite.repos._util import utc_now
from services.studio_catalog.domain.models import CinemaRun, RunStatus


class SqliteCinemaRuns:
    def __init__(self, conn: sqlite3.Connection):
        self._conn = conn

    def create_run(self, run: CinemaRun) -> None:
        self._conn.execute(
            """
            INSERT INTO cinema_runs (
                id, universe_id, series_id, profile, premise, aspect_ratio,
                duration_budget_sec, channel, status, youtube_video_id,
                started_at, completed_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                run.id,
                run.universe_id,
                run.series_id,
                run.profile,
                run.premise,
                run.aspect_ratio,
                run.duration_budget_sec,
                run.channel,
                run.status.value,
                run.youtube_video_id,
                run.started_at or utc_now(),
                run.completed_at,
            ),
        )
        self._conn.commit()

    def update_run(self, run: CinemaRun) -> None:
        self._conn.execute(
            """
            UPDATE cinema_runs SET
                status = ?, youtube_video_id = ?, completed_at = ?
            WHERE id = ?
            """,
            (run.status.value, run.youtube_video_id, run.completed_at, run.id),
        )
        self._conn.commit()

    def get_run(self, run_id: str) -> CinemaRun | None:
        row = self._conn.execute(
            "SELECT * FROM cinema_runs WHERE id = ?", (run_id,)
        ).fetchone()
        if not row:
            return None
        return CinemaRun(
            id=row["id"],
            universe_id=row["universe_id"],
            series_id=row["series_id"],
            profile=row["profile"],
            premise=row["premise"],
            aspect_ratio=row["aspect_ratio"],
            duration_budget_sec=row["duration_budget_sec"],
            channel=row["channel"],
            status=RunStatus(row["status"]),
            youtube_video_id=row["youtube_video_id"],
            started_at=row["started_at"],
            completed_at=row["completed_at"],
        )

    def count_all(self) -> int:
        row = self._conn.execute("SELECT COUNT(*) FROM cinema_runs").fetchone()
        return int(row[0]) if row else 0