from __future__ import annotations

import os

from services.studio_catalog.backends.memory.fake_catalog import FakeStudioCatalog
from services.studio_catalog.backends.sqlite.catalog import SqliteStudioCatalog
from services.studio_catalog.ports import StudioCatalogPort

DEFAULT_DSN = "sqlite:///output/clawupload_studio.db"


def normalize_dsn(dsn: str | None = None) -> str:
    return dsn or os.getenv("CLAWUPLOAD_CATALOG_DSN") or DEFAULT_DSN


def catalog_from_dsn(dsn: str | None = None) -> StudioCatalogPort:
    raw = normalize_dsn(dsn)
    if raw.startswith("memory:"):
        return FakeStudioCatalog()
    if raw.startswith("sqlite:"):
        catalog = SqliteStudioCatalog(raw)
        catalog.migrate()
        return catalog
    raise ValueError(
        f"Unsupported CLAWUPLOAD_CATALOG_DSN {raw!r}. Use sqlite:///… or memory://"
    )