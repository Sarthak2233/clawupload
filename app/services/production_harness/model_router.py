from __future__ import annotations

import os

from core.logger import get_logger
from services.cinema.visual_backend import ComfyUIVisualBackend, VisualBackend
from services.production_harness.adapters.openrouter_backend import OpenRouterCinemaBackend
from services.production_harness.adapters.placeholder_backend import PlaceholderVisualBackend
from services.production_harness.adapters.runway_backend import RunwayVisualBackend
from services.production_harness.adapters.veo_backend import VeoVisualBackend

logger = get_logger(__name__)

BACKEND_ENV = "CLAWUPLOAD_CINEMA_VISUAL_BACKEND"


class ModelRouter:
    """Select visual generation backend from environment and keys."""

    def __init__(self, backend_name: str | None = None):
        self.backend_name = (backend_name or os.getenv(BACKEND_ENV) or "placeholder").strip().lower()

    def resolve(self) -> VisualBackend:
        name = self.backend_name
        if name == "openrouter":
            if not os.getenv("OPENROUTER_API_KEY"):
                logger.warning("OPENROUTER_API_KEY missing; falling back to placeholder visuals")
                return PlaceholderVisualBackend()
            return OpenRouterCinemaBackend()
        if name == "runway":
            if not os.getenv("RUNWAY_API_SECRET"):
                logger.warning("RUNWAY_API_SECRET missing; falling back to placeholder visuals")
                return PlaceholderVisualBackend()
            return RunwayVisualBackend()
        if name == "veo":
            if not (os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY")):
                logger.warning("GOOGLE_API_KEY/GEMINI_API_KEY missing; falling back to placeholder visuals")
                return PlaceholderVisualBackend()
            return VeoVisualBackend()
        if name == "comfyui":
            url = os.getenv("COMFYUI_BASE_URL", "")
            if not url:
                raise ValueError("COMFYUI_BASE_URL required for comfyui backend")
            return ComfyUIVisualBackend(base_url=url)
        if name != "placeholder":
            logger.warning("Unknown cinema backend %s; using placeholder", name)
        return PlaceholderVisualBackend()


def get_visual_backend() -> VisualBackend:
    return ModelRouter().resolve()