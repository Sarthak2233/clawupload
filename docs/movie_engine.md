# Movie / Universe Engine

Canon and phase status live in **[`harness/state/phases.json`](../harness/state/phases.json)** (M0–M5). Cursor plan YAML may disagree—use **[`harness/state/PLAN_INDEX.md`](../harness/state/PLAN_INDEX.md)**.

Schema: [studio_catalog_schema.md](studio_catalog_schema.md). Operator commands: [OPERATIONS_MANUAL.md §15](OPERATIONS_MANUAL.md).

## Shipped (MVP)

| Area | What works today |
|------|------------------|
| **Catalog** | `app/services/studio_catalog/` — DSN `CLAWUPLOAD_CATALOG_DSN` (`sqlite:///` default, `memory://` tests). Public imports **only** from `services.studio_catalog.api`. |
| **Publish vertical** | Exact-hash reuse on shorts/long image/clip generation; CLI `./run.sh catalog publish-stats`. |
| **Cinema vertical** | Universe registry sync, cinema catalog session; `CinemaCanonReuseService` (vertical-local reuse, never `publish_*`); `./run.sh catalog cinema-stats`. |
| **Universes** | YAML under `universes/<id>/`; CLI `./run.sh universe list|show|init`, `character add`, `series add`. |
| **Movie run** | `./run.sh run --pipeline movie` with required flags; `--review-only` for planning artifacts only. |
| **Render path** | Deterministic beat-sheet stub, shot list, continuity report; **placeholder stills** + shared `composer.create_video` → `final.mp4` when not review-only. |
| **Control API (dev)** | Optional `CONTROL_API_BEARER_TOKEN`; `POST /v1/movie/runs`, catalog stats routes. **Not** in Compose by default. |

## Not shipped (see `acceptance_remaining` on M3–M5 in phases.json)

- Movie **YouTube upload** and full episode ledger
- **LLM** beat sheet / OpenRouter cinema visuals (beyond stubs)
- **`--resume`**, rich movie checkpoints
- Per-character dialogue TTS timeline, `cinema_shots` composer mode
- **Tag-pool** publish reuse (`reuse_ratio` in schema doc)
- Production **Control API** (Tailscale Compose, async runs, topic audit HTTP) — phone track **P2–P4**
- **ComfyUI** backend implementation (stub only)
- **`movie_pipeline_flow.svg`** in architecture viewer

## Product tracks

- **Phone remote (P1+):** primary north star in `phases.json` `intent.summary` — Tailscale, Topic Audit, full Control API.
- **Cinema studio (M3 partial+):** parallel experimental track; **P1 does not wait on M5.**