from __future__ import annotations

from typing import Protocol


class VisualBackend(Protocol):
    def generate_still(
        self,
        prompt: str,
        *,
        aspect_ratio: str,
        refs: list[str],
        output_path: str,
        video_config: dict | None = None,
    ) -> str: ...

    def generate_clip(
        self,
        prompt: str,
        *,
        aspect_ratio: str,
        duration_sec: float,
        output_path: str,
        still_path: str | None = None,
        video_config: dict | None = None,
        **kwargs: object,
    ) -> str: ...