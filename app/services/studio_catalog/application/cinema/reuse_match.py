from __future__ import annotations

from services.studio_catalog.domain.models import CinemaGeneration, CinemaReuseQuery


def generation_eligible_for_reuse(
    gen: CinemaGeneration,
    query: CinemaReuseQuery,
    *,
    run_series_id: str | None,
) -> bool:
    if gen.universe_id != query.universe_id:
        return False
    if not gen.reused_blob_id:
        return False
    if query.series_id is not None and run_series_id != query.series_id:
        return False
    if query.character_id is not None and gen.character_id != query.character_id:
        return False
    if query.outfit_preset is not None and gen.outfit_preset != query.outfit_preset:
        return False
    if query.kind and gen.kind != query.kind:
        return False

    if query.usage_role == "flashback" or query.source_generation_id:
        if not query.source_generation_id or gen.id != query.source_generation_id:
            return False
        return True

    if query.canonical_hash:
        return gen.canonical_hash == query.canonical_hash

    return False