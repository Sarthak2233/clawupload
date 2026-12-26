# Cursor plan index (not phase truth)

**Authoritative phase status:** [`phases.json`](phases.json) only.  
**Authoritative cinema/catalog schema:** [`docs/studio_catalog_schema.md`](../../docs/studio_catalog_schema.md).

| Plan file | Role | Agent guidance |
|-----------|------|----------------|
| [`.cursor/plans/movie_universe_engine_b0b25096.plan.md`](../../.cursor/plans/movie_universe_engine_b0b25096.plan.md) | Long-form **spec** for M0–M5 scope | YAML todos may read `completed`; treat the plan **body** + `phases.json` `acceptance_*` as truth—not frontmatter alone. |
| [`.cursor/plans/studio_catalog_simplified_701e8209.plan.md`](../../.cursor/plans/studio_catalog_simplified_701e8209.plan.md) | **Historical** replan for `studio_catalog` layout | S1 todos = done in repo. M3–M5 completion is **not** implied by plan todos `s3-movie-spine` / `s4-s5-control-polish`. |
| [`.cursor/plans/catalog_import_cleanup_dfebffee.plan.md`](../../.cursor/plans/catalog_import_cleanup_dfebffee.plan.md) | **Complete** — single `services.studio_catalog.api` import | Safe to ignore implementation steps; code matches. |

When docs disagree, resolve in this order:

1. `harness/state/phases.json` (`status`, `acceptance_met`, `acceptance_remaining`)
2. `docs/movie_engine.md` (cinema MVP boundaries)
3. `docs/OPERATIONS_MANUAL.md` (operator commands)
4. Cursor plan markdown (design notes only)