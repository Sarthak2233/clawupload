from __future__ import annotations

from services.universe.registry import UniverseRegistry
from services.universe.schema import SeriesArc


def resolve_series(universe_id: str, series_id: str | None) -> SeriesArc | None:
    if not series_id:
        return None
    return UniverseRegistry().load_series(universe_id, series_id)