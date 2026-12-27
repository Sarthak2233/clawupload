"""Backward-compatible re-exports; prefer services.studio_media."""

from __future__ import annotations

from services.studio_media.comfyui import ComfyUIVisualBackend
from services.studio_media.openrouter import OpenRouterVisualBackend
from services.studio_media.protocol import VisualBackend

__all__ = ["VisualBackend", "OpenRouterVisualBackend", "ComfyUIVisualBackend"]