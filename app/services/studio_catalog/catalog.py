from __future__ import annotations

from functools import lru_cache

from services.studio_catalog.backends.from_dsn import catalog_from_dsn, normalize_dsn
from services.studio_catalog.ports import StudioCatalogPort


@lru_cache(maxsize=1)
def get_studio_catalog() -> StudioCatalogPort:
    return catalog_from_dsn(normalize_dsn())


def reset_studio_catalog_cache() -> None:
    get_studio_catalog.cache_clear()