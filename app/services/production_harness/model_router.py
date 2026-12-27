"""Deprecated: use services.studio_media.router.resolve_visual_backend."""

from __future__ import annotations

from services.studio_media.protocol import VisualBackend
from services.studio_media.router import resolve_visual_backend


class ModelRouter:
    """Thin shim over studio_media.router (one release)."""

    def __init__(self, backend_name: str | None = None):
        self.backend_name = backend_name

    def resolve(self) -> VisualBackend:
        return resolve_visual_backend(self.backend_name)


def get_visual_backend() -> VisualBackend:
    return resolve_visual_backend(None)