from __future__ import annotations

from services.production_harness.adapters.placeholder_backend import PlaceholderVisualBackend


class RunwayVisualBackend(PlaceholderVisualBackend):
    """Runway adapter stub — delegates to placeholder until API client is configured."""

    def generate_still(self, prompt: str, *, aspect_ratio: str, refs: list[str], output_path: str, video_config: dict | None = None) -> str:  # noqa: E501
        return super().generate_still(
            prompt,
            aspect_ratio=aspect_ratio,
            refs=refs,
            output_path=output_path,
            video_config=video_config,
        )