from __future__ import annotations

from typing import Protocol

from services.studio_catalog.ports import StudioCatalogPort


class CatalogBackend(Protocol):
    """Factory protocol for pluggable catalog storage."""

    def open(self) -> StudioCatalogPort: ...