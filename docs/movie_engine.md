# Movie / Universe Engine

Canon and phase status live in **[`harness/state/phases.json`](../harness/state/phases.json)** (M0–M7). Product lens: **[`PRODUCT_LENS.md`](PRODUCT_LENS.md)**. Capability matrix: **[`STUDIO_CAPABILITY_MATRIX.md`](STUDIO_CAPABILITY_MATRIX.md)**. Inner harness design: **[`harness/state/PRODUCTION_HARNESS.md`](../harness/state/PRODUCTION_HARNESS.md)**.

Cursor plan YAML may disagree—use **[`harness/state/PLAN_INDEX.md`](../harness/state/PLAN_INDEX.md)**.

Schema: [studio_catalog_schema.md](studio_catalog_schema.md). Operator commands: [OPERATIONS_MANUAL.md §15](OPERATIONS_MANUAL.md).

## Shipped (MVP)

| Area | What works today |
|------|------------------|
| **Catalog** | `app/services/studio_catalog/` — DSN `CLAWUPLOAD_CATALOG_DSN` (`sqlite:///` default, `memory://` tests). Public imports **only** from `services.studio_catalog.api`. |
| **Publish vertical** | Cross-channel exact-hash reuse, then similar-prompt reuse, on shorts/long image/clip generation; CLI `./run.sh catalog publish-stats`. |
| **Cinema vertical** | Universe registry sync, cinema catalog session; `CinemaCanonReuseService` (vertical-local reuse, never `publish_*`); `./run.sh catalog cinema-stats`. |
| **Universes** | YAML under `universes/<id>/`; CLI `./run.sh universe list|show|init`, `character add`, `series add`. Control API can create a universe, add a character, and generate a portrait still into `characters/refs/`. |
| **Movie run** | `./run.sh run --pipeline movie` with required flags; `--review-only` for planning artifacts only. |
| **Render path** | LLM beat sheet (with fallback), shot list, continuity report; `studio_media` stills with aspect + reference images; `generate_clip` for video shots; shared `composer.create_video` → `final.mp4` when not review-only. Placeholder backend remains the offline default. |
| **Control API** | Bearer-required Control API; Compose `control_api` service; async movie runs, list/get, approve, resume. |
| **Production harness (M6 partial)** | `ProductionDirector` calls planning QC, bounded repair, and post-render master QC. Approvals support `Story`, `CanonRefs`, `Board`, and `Picture`; full continuity arms `Board` and `Picture`. |
| **VCE pairing (M7 partial)** | `CapabilityResolver`, `GET /v1/studio/capabilities`, `warn_and_block_render` on incompatible visual backend pairings. |

## Not shipped (see `acceptance_remaining` on M3–M7 in phases.json)

- Movie **YouTube upload** and full episode ledger
- Per-character dialogue TTS timeline, `cinema_shots` composer mode
- Inferential vision shot reviewer and ComfyUI clip workflow

## Product tracks

- **Phone remote (P1+):** primary north star in `phases.json` `intent.summary` — Tailscale, Topic Audit, full Control API.
- **Cinema studio (M3–M7 partial):** parallel experimental track; **P1 does not wait on cinema completion.**