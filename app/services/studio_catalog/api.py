"""Public catalog API — only supported import path from pipelines, generators, CLI, and tests.

Implementation lives under ``application/`` and ``backends/``; do not import those modules
from outside ``services.studio_catalog`` except for low-level SQLite test helpers documented below.
"""

from __future__ import annotations

from services.studio_catalog.application.blobs import (
    file_sha256,
    persist_to_archive,
    verify_blob,
)
from services.studio_catalog.application.cinema.canon_reuse import (
    CinemaCanonReuseService,
    load_cinema_catalog_config,
)
from services.studio_catalog.application.cinema.cinema_shot_hash import cinema_shot_canonical_hash
from services.studio_catalog.application.cinema.flashback import CinemaReuseService
from services.studio_catalog.application.cinema.session import (
    cinema_catalog_enabled,
    cinema_catalog_session,
)
from services.studio_catalog.application.publish.canonical import scene_visual_hash
from services.studio_catalog.application.publish.context import (
    PublishCatalogContext,
    get_publish_catalog_context,
    reset_publish_catalog_context,
    set_publish_catalog_context,
)
from services.studio_catalog.application.publish.reuse import PublishReuseService
from services.studio_catalog.application.publish.session import publish_catalog_session
from services.studio_catalog.backends.memory.fake_catalog import FakeStudioCatalog, as_port
from services.studio_catalog.backends.sqlite.catalog import SqliteStudioCatalog
from services.studio_catalog.catalog import get_studio_catalog, reset_studio_catalog_cache

__all__ = [
    "CinemaCanonReuseService",
    "CinemaReuseService",
    "cinema_shot_canonical_hash",
    "load_cinema_catalog_config",
    "FakeStudioCatalog",
    "PublishCatalogContext",
    "PublishReuseService",
    "SqliteStudioCatalog",
    "as_port",
    "cinema_catalog_enabled",
    "cinema_catalog_session",
    "file_sha256",
    "get_publish_catalog_context",
    "get_studio_catalog",
    "persist_to_archive",
    "publish_catalog_session",
    "reset_publish_catalog_context",
    "reset_studio_catalog_cache",
    "scene_visual_hash",
    "set_publish_catalog_context",
    "verify_blob",
]