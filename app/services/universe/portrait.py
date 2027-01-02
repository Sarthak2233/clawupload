from __future__ import annotations

import os
from pathlib import Path

from services.studio_media.router import resolve_visual_backend
from services.universe.registry import UniverseRegistry

_VIEW_PROMPTS: dict[str, str] = {
    "front": "front-facing neutral portrait, clear facial features, plain studio lighting",
    "three_quarter": "three-quarter angle medium shot, consistent face and hairstyle, natural expression",
    "full_body": "full-body standing turnaround reference, neutral pose, consistent proportions and outfit",
}


def _select_backend_name() -> str:
    from services.compute_hub.client import should_route_to_hub
    from services.production_harness.continuity_profile import ContinuityProfile
    from services.production_harness.infra_health import check_comfyui

    profile = ContinuityProfile.from_env()
    if profile.visual_backend == "colab_hub" or should_route_to_hub("comfy_still"):
        return "colab_hub"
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


def generate_character_canon_pack(
    universe_id: str,
    char_id: str,
    *,
    views: tuple[str, ...] = ("front", "three_quarter", "full_body"),
    registry: UniverseRegistry | None = None,
) -> list[str]:
    """Auto-generate multi-angle reference sheets from text traits (no manual uploads required)."""
    reg = registry or UniverseRegistry()
    bible = reg.load_bible(universe_id)
    sheet = reg.load_character(universe_id, char_id)
    pack_dir = reg.universe_path(universe_id) / "characters" / "refs" / char_id
    pack_dir.mkdir(parents=True, exist_ok=True)
    backend = resolve_visual_backend(_select_backend_name())
    aspect = bible.default_aspect_ratio or "16:9"
    created: list[str] = []
    current_refs = [str(reg.universe_path(universe_id) / r) for r in sheet.reference_images]

    for view in views:
        view_hint = _VIEW_PROMPTS.get(view, view)
        outfit_desc = next((o.description for o in sheet.outfits.values()), "")
        parts = [
            bible.style_prefix.strip(),
            f"Character design sheet for {sheet.display_name}: {view_hint}.",
            sheet.immutable_traits.strip(),
            f"Outfit: {outfit_desc}." if outfit_desc else "",
        ]
        prompt = " ".join(p for p in parts if p)
        dest = pack_dir / f"{view}.png"
        backend.generate_still(
            prompt,
            aspect_ratio=aspect,
            refs=current_refs[:3],
            output_path=str(dest),
            video_config={"aspect_ratio": aspect},
        )
        rel = str(Path("characters") / "refs" / char_id / f"{view}.png")
        reg.add_character_reference(universe_id, char_id, rel)
        current_refs.append(str(dest))
        created.append(rel)
    return created
