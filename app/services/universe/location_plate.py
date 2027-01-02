from __future__ import annotations

from pathlib import Path

from services.studio_media.router import resolve_visual_backend
from services.universe.portrait import _select_backend_name
from services.universe.registry import UniverseRegistry


def generate_location_plate(
    universe_id: str,
    loc_id: str,
    *,
    registry: UniverseRegistry | None = None,
) -> str:
    """Auto-generate a canonical establishing plate for an environment/location (no manual upload needed)."""
    reg = registry or UniverseRegistry()
    bible = reg.load_bible(universe_id)
    loc = reg.load_location(universe_id, loc_id)
    refs_dir = reg.universe_path(universe_id) / "locations" / "refs"
    refs_dir.mkdir(parents=True, exist_ok=True)
    dest = refs_dir / f"{loc_id}.png"
    parts = [
        bible.style_prefix.strip(),
        f"Wide cinematic establishing plate of {loc.display_name}. No characters in frame.",
        loc.environment_traits.strip(),
        f"Lighting: {loc.lighting_default.strip()}." if loc.lighting_default.strip() else "",
    ]
    prompt = " ".join(p for p in parts if p)
    aspect = bible.default_aspect_ratio or "16:9"
    backend = resolve_visual_backend(_select_backend_name())
    backend.generate_still(
        prompt,
        aspect_ratio=aspect,
        refs=[str(reg.universe_path(universe_id) / r) for r in loc.reference_images[:2]],
        output_path=str(dest),
        video_config={"aspect_ratio": aspect},
    )
    rel = str(Path("locations") / "refs" / f"{loc_id}.png")
    reg.add_location_reference(universe_id, loc_id, rel)
    return rel
