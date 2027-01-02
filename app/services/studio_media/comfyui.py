from __future__ import annotations

from services.studio_media.comfyui_client import generate_still_via_comfy


class ComfyUIVisualBackend:
    """Local ComfyUI on Tailscale (full continuity mode only)."""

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
        still_path: str | None = None,
        video_config: dict | None = None,
        **_: object,
    ) -> str:
        raise NotImplementedError("ComfyUI clip workflow not configured (set COMFYUI_WORKFLOW_CLIP_JSON)")