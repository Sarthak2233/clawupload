from __future__ import annotations

from services.studio_catalog.backends.sqlite.connection import connect
from services.studio_catalog.backends.sqlite.migrate import migrate
from services.studio_catalog.backends.sqlite.repos.blobs import SqliteBlobs
from services.studio_catalog.backends.sqlite.repos.cinema_generations import SqliteCinemaGenerations
from services.studio_catalog.backends.sqlite.repos.cinema_runs import SqliteCinemaRuns
from services.studio_catalog.backends.sqlite.repos.cinema_series import SqliteCinemaSeries
from services.studio_catalog.backends.sqlite.repos.cinema_universes import SqliteCinemaUniverses
from services.studio_catalog.backends.sqlite.repos.vertical_blob_bridge import SqliteVerticalBlobBridge
from services.studio_catalog.backends.sqlite.repos.publish_generations import SqlitePublishGenerations
from services.studio_catalog.backends.sqlite.repos.publish_reuse_events import SqlitePublishReuseEvents
from services.studio_catalog.backends.sqlite.repos.publish_runs import SqlitePublishRuns
from services.studio_catalog.domain.models import CatalogTableCounts


class SqliteStudioCatalog:
    def __init__(self, dsn: str | None = None):
        self._dsn = dsn
        self._conn = connect(dsn)
        self.publish_runs = SqlitePublishRuns(self._conn)
        self.publish_generations = SqlitePublishGenerations(self._conn)
        self.blobs = SqliteBlobs(self._conn)
        self.publish_reuse_events = SqlitePublishReuseEvents(self._conn)
        self.cinema_universes = SqliteCinemaUniverses(self._conn)
        self.cinema_series = SqliteCinemaSeries(self._conn)
        self.cinema_runs = SqliteCinemaRuns(self._conn)
        self.cinema_generations = SqliteCinemaGenerations(self._conn)
        self.vertical_blob_bridge = SqliteVerticalBlobBridge(self._conn)

    def migrate(self) -> None:
        migrate(self._conn)

    def table_counts(self) -> CatalogTableCounts:
        return CatalogTableCounts(
            publish_runs=self.publish_runs.count_all(),
            publish_generations=self.publish_generations.count_all(),
            media_blobs=self.blobs.count_all(),
            cinema_universes=self.cinema_universes.count_all(),
            cinema_runs=self.cinema_runs.count_all(),
            cinema_generations=self.cinema_generations.count_all(),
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
        runs_row = self._conn.execute(
            "SELECT COUNT(*) FROM publish_runs WHERE UPPER(COALESCE(channel, '')) = ?",
            (ch,),
        ).fetchone()
        gens_row = self._conn.execute(
            """
            SELECT COUNT(*) FROM publish_generations g
            JOIN publish_runs r ON r.id = g.run_id
            WHERE UPPER(COALESCE(r.channel, '')) = ?
            """,
            (ch,),
        ).fetchone()
        blobs_row = self._conn.execute(
            """
            SELECT COUNT(DISTINCT gb.blob_id) FROM publish_generation_blobs gb
            JOIN publish_generations g ON g.id = gb.generation_id
            JOIN publish_runs r ON r.id = g.run_id
            WHERE UPPER(COALESCE(r.channel, '')) = ?
            """,
            (ch,),
        ).fetchone()
        return {
            "publish_runs": int(runs_row[0]) if runs_row else 0,
            "generations": int(gens_row[0]) if gens_row else 0,
            "blobs": int(blobs_row[0]) if blobs_row else 0,
        }

    def cinema_stats(self, *, universe_ids: list[str] | None = None) -> dict[str, int]:
        if universe_ids is None:
            c = self.table_counts()
            return {
                "cinema_universes": c.cinema_universes,
                "cinema_runs": c.cinema_runs,
                "cinema_generations": c.cinema_generations,
            }
        if not universe_ids:
            return {"cinema_universes": 0, "cinema_runs": 0, "cinema_generations": 0}
        placeholders = ",".join("?" for _ in universe_ids)
        params = tuple(universe_ids)
        u_row = self._conn.execute(
            f"SELECT COUNT(*) FROM cinema_universes WHERE id IN ({placeholders})",
            params,
        ).fetchone()
        r_row = self._conn.execute(
            f"SELECT COUNT(*) FROM cinema_runs WHERE universe_id IN ({placeholders})",
            params,
        ).fetchone()
        g_row = self._conn.execute(
            f"SELECT COUNT(*) FROM cinema_generations WHERE universe_id IN ({placeholders})",
            params,
        ).fetchone()
        return {
            "cinema_universes": int(u_row[0]) if u_row else 0,
            "cinema_runs": int(r_row[0]) if r_row else 0,
            "cinema_generations": int(g_row[0]) if g_row else 0,
        }

    def close(self) -> None:
        self._conn.close()