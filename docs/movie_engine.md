# Movie / Universe Engine

Canon and phase status live in **[`harness/state/phases.json`](../harness/state/phases.json)** (M0–M7). Product lens: **[`PRODUCT_LENS.md`](PRODUCT_LENS.md)**. Capability matrix: **[`STUDIO_CAPABILITY_MATRIX.md`](STUDIO_CAPABILITY_MATRIX.md)**. Inner harness design: **[`harness/state/PRODUCTION_HARNESS.md`](../harness/state/PRODUCTION_HARNESS.md)**.

Cursor plan YAML may disagree—use **[`harness/state/PLAN_INDEX.md`](../harness/state/PLAN_INDEX.md)**.

Schema: [studio_catalog_schema.md](studio_catalog_schema.md). Operator commands: [OPERATIONS_MANUAL.md §15](OPERATIONS_MANUAL.md).

## Shipped (MVP + M8)

| Area | What works today |
|------|------------------|
| **Catalog** | `app/services/studio_catalog/` — DSN `CLAWUPLOAD_CATALOG_DSN` (`sqlite:///` default, `memory://` tests). Public imports **only** from `services.studio_catalog.api`. |
| **Publish vertical** | Cross-channel exact-hash reuse, then similar-prompt reuse, on shorts/long image/clip generation; CLI `./run.sh catalog publish-stats`. |
| **Cinema vertical** | Universe registry sync, cinema catalog session; `CinemaCanonReuseService` (vertical-local reuse, never `publish_*`); `./run.sh catalog cinema-stats`. |
| **Universes & Auto-Canon (`M8`)** | YAML under `universes/<id>/`; auto-generated **Character Canon Packs** (`front`/`three_quarter`/`full_body`), **Location Plates** (`locations/<loc>.yaml`), and **Character Voice Seeds** (`Qwen3-TTS VoiceDesign`, Apache 2.0 — zero manual recordings required!). |
| **Director Camera (`M8`)** | `movie_assembler.py` sets `zoom_ratio=0.0` + `director_camera_mode=True`: zero forced Ken Burns zoom; `push_in`/`pull_back`/`pan` run **only** when `shot_list.json` asks. *(Shorts/Long keep `0.02`.)* |
| **Multi-Speaker Dialogue (`M8`)** | Optional `dialogue[]` turns in `beat_sheet_schema.py`, Colab GPU Hub-aware `resolve_voice_plan()` (`multi_tts_hub` → `multi_xtts` → `narrator_gtts`), speaker-hashed cache keys, and `dialogue_audio.py` timeline stitcher. |
| **All-Video I2V, Lip-Sync & Hard Spend Cap (Plan 3)** | `movie_pilot_90s` 90s pilot preset, `render_mode: hybrid | all_video`, dynamic `resolve_image_model()`/`resolve_video_model()`, `/api/v1/videos/models` probe, `frame_images[first_frame]` + FFmpeg last-frame chaining (`location_id`), `I2VRejectedError` pause on HTTP 400, Free `T4` `MuseTalk` → `happywan` (480p) / `gemini-omni-1.2-flash` (720p) failover, and atomic `spend_ledger.json` enforcing `max_movie_cost_usd` (\$20 default). |
| **Run Tracing (All Verticals)** | Structured secret-free JSONL traces at `output/traces/<pipeline>/<run_id>/events.jsonl` (`studio runs list|trace`, `GET /v1/runs/{id}/trace`, UI Trace drawer) + opt-in OpenTelemetry exporter (`CLAWUPLOAD_OTEL_ENDPOINT`). |
| **Two-Way Casting, Plot Mandates & Crew Graph (`M9`/`M10`)** | REST turn-based **Casting & Story Room** chat (`Propose → Confirm → Lock`), character model preview + approve/reject, `auto_cast_policy` (`confirm_all \| auto_minor_only \| auto_all`), soft-retirement (`active\|dormant\|departed\|deceased\|flashback_only` — never deletes YAML), `plot_mandates.yaml` + `--plot-prompt`, `CinemaCrewGraph` (SQLite checkpointing, `max_repairs=2` Vision Critic loop). |
| **Movie run** | `./run.sh run --pipeline movie` with required flags (plus `--render-mode hybrid|all_video`, `movie estimate`); `--review-only` for planning artifacts only. |
| **Control API & PWA** | Bearer-required Control API; async movie runs, approvals, canon packs, location plates, voice seed trigger. |

## Remaining (`acceptance_remaining` in phases.json)

- Movie **YouTube upload** and full episode ledger (`M3`)
- Live Colab verification of `Qwen3-TTS VoiceDesign` WAV quality & multi-speaker episode render (`M8`)
- Optional manual WAV/reference upload UI in `CinemaScreen` (`M8`)
- Inferential vision shot reviewer and ComfyUI clip workflow (`M6`/`M7`)

## Product tracks

- **Phone remote (P1+):** primary north star in `phases.json` `intent.summary` — Tailscale, Topic Audit, full Control API.
- **Cinema studio (M3–M7 partial):** parallel experimental track; **P1 does not wait on cinema completion.**