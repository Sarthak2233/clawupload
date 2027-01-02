"""Automatic episode sequel recap extraction and idempotent episode_log.yaml recording."""

from __future__ import annotations

from typing import Any

from services.universe.registry import UniverseRegistry
from services.universe.schema import EpisodeLogEntry


def build_episode_recap(
    beat_sheet: dict[str, Any],
    run_id: str,
    *,
    series_id: str | None = None,
) -> EpisodeLogEntry:
    """Extract a deterministic zero-GPU sequel recap from a completed episode beat_sheet."""
    scenes = [s for s in (beat_sheet.get("scenes") or []) if isinstance(s, dict)]
    title = str(beat_sheet.get("title") or beat_sheet.get("premise") or run_id).strip()[:120]
    premise = str(beat_sheet.get("premise") or "").strip()[:320]
    snippets = [str(s.get("narration") or "").strip() for s in scenes if str(s.get("narration") or "").strip()]
    summary = " ".join(snippets[:3])[:480]
    ending_state = snippets[-1][:240] if snippets else ""
    cliffhanger = str(beat_sheet.get("cliffhanger") or "").strip()[:240]
    if not cliffhanger and beat_sheet.get("story_mode") != "standalone" and ending_state.endswith("?"):
        cliffhanger = ending_state
    cast: list[str] = []
    for cid in beat_sheet.get("characters") or []:
        clean = str(cid).strip()
        if clean and clean not in cast:
            cast.append(clean)
    for sc in scenes:
        fc = str(sc.get("focus_character") or "").strip()
        if fc and fc != "narrator" and fc not in cast:
            cast.append(fc)
    return EpisodeLogEntry(
        episode_number=0,
        run_id=str(run_id),
        title=title,
        premise=premise,
        summary=summary,
        ending_state=ending_state,
        cliffhanger=cliffhanger,
        characters_seen=cast,
        series_id=series_id or beat_sheet.get("series_id"),
    )


def record_completed_episode(
    universe_id: str,
    run_id: str,
    beat_sheet: dict[str, Any],
    *,
    series_id: str | None = None,
    registry: UniverseRegistry | None = None,
) -> EpisodeLogEntry:
    """Idempotently append a completed episode recap to universes/<U>/episode_log.yaml."""
    reg = registry or UniverseRegistry()
    entry = build_episode_recap(beat_sheet, run_id, series_id=series_id)
    return reg.append_episode_log(universe_id, entry)
