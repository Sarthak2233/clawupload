from __future__ import annotations

from typing import Protocol


class VisualBackend(Protocol):
    def generate_still(self, prompt: str, *, aspect_ratio: str, refs: list[str]) -> str: ...

    def generate_clip(self, prompt: str, *, aspect_ratio: str, duration_sec: float) -> str: ...


class OpenRouterVisualBackend:
    """Default visual backend; delegates to existing media generators."""

    pass


class ComfyUIVisualBackend:
    """M5 pluggable adapter stub — implement IP-Adapter workflows here."""

    def __init__(self, base_url: str):
        self.base_url = base_url

    def generate_still(self, prompt: str, *, aspect_ratio: str, refs: list[str]) -> str:
        raise NotImplementedError("ComfyUI backend not configured")