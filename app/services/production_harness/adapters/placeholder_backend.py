from __future__ import annotations

from services.cinema.openrouter_visual_backend import write_placeholder_still
from services.video.frame_geometry import resolve_frame_size


class PlaceholderVisualBackend:
    """MVP placeholder frames (default cinema path)."""

    def generate_still(
        self,
        prompt: str,
        *,
        aspect_ratio: str,
        refs: list[str],
        output_path: str,
        video_config: dict | None = None,
    ) -> str:
        cfg = dict(video_config or {})
        cfg.setdefault("aspect_ratio", aspect_ratio)
        w, h = resolve_frame_size(cfg)
        return write_placeholder_still(output_path, width=w, height=h, label=prompt[:60])

    def generate_clip(
        self,
        prompt: str,
        *,
        aspect_ratio: str,
        duration_sec: float,
        output_path: str,
        **_: object,
    ) -> str:
        # Clips not generated in placeholder mode; composer uses stills.
        return self.generate_still(
            prompt,
            aspect_ratio=aspect_ratio,
            refs=[],
            output_path=output_path.replace(".mp4", ".png"),
            video_config={"aspect_ratio": aspect_ratio},
        )