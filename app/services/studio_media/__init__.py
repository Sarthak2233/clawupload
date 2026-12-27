"""Shared visual generation for publish and cinema (OpenRouter, placeholder, optional ComfyUI)."""

from services.studio_media.api import resolve_visual_backend
from services.studio_media.protocol import VisualBackend

__all__ = ["VisualBackend", "resolve_visual_backend"]