from __future__ import annotations

from services.cinema.duration_budgeter import DurationBudget
from services.universe.schema import UniverseBible


def build_beat_sheet(
    *,
    premise: str,
    budget: DurationBudget,
    universe_id: str,
    characters: list[str],
    outfits: dict[str, str],
    bible: UniverseBible,
    series_id: str | None = None,
) -> dict:
    """M3 MVP beat sheet (deterministic from premise; LLM hook later)."""
    per_scene = max(1, int(budget.words_per_scene_ceiling))
    scenes = []
    for i in range(budget.scene_count):
        lead = characters[i % len(characters)] if characters else "narrator"
        outfit = outfits.get(lead, "")
        line = (
            f"Scene {i + 1}. {premise.strip()} "
            f"Focus on {lead}"
            + (f" in {outfit} outfit." if outfit else ".")
        )
        words = line.split()
        if len(words) > per_scene:
            line = " ".join(words[:per_scene])
        scenes.append(
            {
                "index": i,
                "narration": line,
                "focus_character": lead,
                "outfit": outfit,
                "visual_prompt": f"{bible.style_prefix} {line}".strip(),
            }
        )
    return {
        "premise": premise,
        "scene_count": budget.scene_count,
        "universe_id": universe_id,
        "series_id": series_id,
        "characters": characters,
        "outfits": outfits,
        "default_aspect_ratio": bible.default_aspect_ratio,
        "scenes": scenes,
    }