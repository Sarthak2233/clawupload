from __future__ import annotations

import os
from pathlib import Path

from services.studio_media.router import resolve_visual_backend
from services.universe.registry import UniverseRegistry


def _select_backend_name() -> str:
    from services.production_harness.continuity_profile import ContinuityProfile
    from services.production_harness.infra_health import check_comfyui

    profile = ContinuityProfile.from_env()
    if profile.mode == "full" and profile.comfyui_base_url and check_comfyui(profile.comfyui_base_url):
        return "comfyui"
    if os.getenv("OPENROUTER_API_KEY"):
        return "openrouter"
    return "placeholder"


def generate_character_portrait(
    universe_id: str,
    char_id: str,
    *,
    registry: UniverseRegistry | None = None,
) -> str:
    """Write a still under universes/<id>/characters/refs and record it on the sheet."""
    reg = registry or UniverseRegistry()
    bible = reg.load_bible(universe_id)
    sheet = reg.load_character(universe_id, char_id)
    refs_dir = reg.universe_path(universe_id) / "characters" / "refs"
    refs_dir.mkdir(parents=True, exist_ok=True)
    dest = refs_dir / f"{char_id}.png"
    prompt_parts = [
        bible.style_prefix.strip(),
        f"Character portrait of {sheet.display_name}.",
        sheet.immutable_traits.strip(),
    ]
    prompt = " ".join(p for p in prompt_parts if p)
    backend = resolve_visual_backend(_select_backend_name())
    backend.generate_still(
        prompt,
        aspect_ratio=bible.default_aspect_ratio or "16:9",
        refs=list(sheet.reference_images),
        output_path=str(dest),
        video_config={"aspect_ratio": bible.default_aspect_ratio or "16:9"},
    )
    rel = str(Path("characters") / "refs" / f"{char_id}.png")
    reg.add_character_reference(universe_id, char_id, rel)
    return rel
