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

    def close(self) -> None:
        self._conn.close()