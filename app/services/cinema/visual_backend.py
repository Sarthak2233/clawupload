from __future__ import annotations

from typing import Protocol


class VisualBackend(Protocol):
    def generate_still(self, prompt: str, *, aspect_ratio: str, refs: list[str]) -> str: ...

    def generate_clip(self, prompt: str, *, aspect_ratio: str, duration_sec: float) -> str: ...


class OpenRouterVisualBackend:
    """Delegates to production_harness OpenRouterCinemaBackend."""

    def __init__(self) -> None:
        from services.production_harness.adapters.openrouter_backend import OpenRouterCinemaBackend

        self._inner = OpenRouterCinemaBackend()

    def generate_still(self, prompt: str, *, aspect_ratio: str, refs: list[str], output_path: str, video_config: dict | None = None) -> str:  # noqa: E501
        return self._inner.generate_still(
            prompt,
            aspect_ratio=aspect_ratio,
            refs=refs,
            output_path=output_path,
            video_config=video_config,
        )

    def generate_clip(self, prompt: str, *, aspect_ratio: str, duration_sec: float, output_path: str, **kwargs: object) -> str:
        return self._inner.generate_clip(
            prompt,
            aspect_ratio=aspect_ratio,
            duration_sec=duration_sec,
            output_path=output_path,
            **kwargs,
        )


class ComfyUIVisualBackend:
    """ComfyUI queue client — workflow JSON from COMFYUI_WORKFLOW_STILL_JSON."""

    def __init__(self, base_url: str):
        self.base_url = base_url

    def generate_still(
        self,
        prompt: str,
        *,
        aspect_ratio: str,
        refs: list[str],
        output_path: str,
        video_config: dict | None = None,
    ) -> str:
        from services.production_harness.comfyui_client import generate_still_via_comfy

        return generate_still_via_comfy(
            self.base_url,
            prompt,
            output_path=output_path,
            refs=refs,
        )

    def generate_clip(
        self,
        prompt: str,
        *,
        aspect_ratio: str,
        duration_sec: float,
        output_path: str,
        **kwargs: object,
    ) -> str:
        raise NotImplementedError("ComfyUI clip workflow not configured (set COMFYUI_WORKFLOW_CLIP_JSON)")