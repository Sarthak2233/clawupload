from __future__ import annotations

import os

from core.logger import get_logger
from services.cinema.openrouter_visual_backend import write_placeholder_still
from services.media import image_generator
from services.video.frame_geometry import resolve_frame_size

logger = get_logger(__name__)


class OpenRouterCinemaBackend:
    """Cinema stills via existing OpenRouter image generator."""

    def generate_still(
        self,
        prompt: str,
        *,
        aspect_ratio: str,
        refs: list[str],
        output_path: str,
        video_config: dict | None = None,
    ) -> str:
        if not os.getenv("OPENROUTER_API_KEY"):
            cfg = dict(video_config or {})
            cfg.setdefault("aspect_ratio", aspect_ratio)
            w, h = resolve_frame_size(cfg)
            return write_placeholder_still(output_path, width=w, height=h, label=prompt[:60])
        cfg = dict(video_config or {})
        cfg.setdefault("aspect_ratio", aspect_ratio)
        style = cfg.get("style", "cinematic")
        full_prompt = prompt
        if refs:
            full_prompt += f" Reference assets: {', '.join(refs[:3])}."
        try:
            return image_generator.generate_single_image(full_prompt, output_path)
        except Exception as exc:
            w, h = resolve_frame_size(cfg)
            logger.warning("OpenRouter still failed (%s); placeholder for %s", exc, output_path)
            return write_placeholder_still(output_path, width=w, height=h, label=prompt[:60])

    def generate_clip(
        self,
        prompt: str,
        *,
        aspect_ratio: str,
        duration_sec: float,
        output_path: str,
        still_path: str | None = None,
        video_config: dict | None = None,
    ) -> str:
        # Clip generation reuses long-form video job utilities when configured.
        try:
            from services.video.openrouter_video_generator import generate_silent_video_clip

            return generate_silent_video_clip(
                prompt,
                output_path,
                duration=max(2, min(int(duration_sec), 10)),
                aspect_ratio=aspect_ratio,
            )
        except Exception as exc:
            logger.warning("OpenRouter clip generation unavailable: %s", exc)
        return self.generate_still(
            prompt,
            aspect_ratio=aspect_ratio,
            refs=[],
            output_path=output_path.replace(".mp4", ".png") if output_path.endswith(".mp4") else output_path,
            video_config=video_config,
        )