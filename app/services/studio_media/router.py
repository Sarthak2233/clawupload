from __future__ import annotations

import os

from core.logger import get_logger
from services.studio_media.comfyui import ComfyUIVisualBackend
from services.studio_media.openrouter import OpenRouterVisualBackend
from services.studio_media.placeholder import PlaceholderVisualBackend
from services.studio_media.protocol import VisualBackend

logger = get_logger(__name__)

BACKEND_ENV = "CLAWUPLOAD_CINEMA_VISUAL_BACKEND"


def resolve_visual_backend(backend_name: str | None = None) -> VisualBackend:
    """Select cinema visual backend: openrouter, comfyui, or placeholder."""
    name = (backend_name or os.getenv(BACKEND_ENV) or "placeholder").strip().lower()
    if name == "openrouter":
        if not os.getenv("OPENROUTER_API_KEY"):
            logger.warning("OPENROUTER_API_KEY missing; falling back to placeholder visuals")
            return PlaceholderVisualBackend()
        return OpenRouterVisualBackend()
    if name == "comfyui":
        url = os.getenv("COMFYUI_BASE_URL", "")
        if not url:
            raise ValueError("COMFYUI_BASE_URL required for comfyui backend")
        return ComfyUIVisualBackend(base_url=url)
    if name != "placeholder":
        logger.warning("Unknown cinema backend %s; using placeholder", name)
    return PlaceholderVisualBackend()