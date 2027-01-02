# ClawUpload Agent Operational Manual (`AGENTS.md`)

Governs AI coding agents in ClawUpload. Read this file once; reach out to the disclosed references below only when your branch triggers them.

## Context Pointers (Read On Demand)

| Reach when… | Document |
|---|---|
| Picking the next phase or checking `acceptance_remaining` | [`harness/state/phases.json`](harness/state/phases.json) (priority 1) |
| Reading `.agents/plans/*` or resolving doc conflicts | [`harness/state/PLAN_INDEX.md`](harness/state/PLAN_INDEX.md) · [`harness/state/AGENT_ROUTING.md`](harness/state/AGENT_ROUTING.md) |
| Adding/changing modules, DB tables, storage, models, routes, or screens | [`.agents/rules/07-clawupload-documentation.mdc`](.agents/rules/07-clawupload-documentation.mdc) (Auto-Doc-Sync rule) |
| Looking up any module, CLI command, API route, config key, or run mode | [`docs/SYSTEM_REFERENCE.md`](docs/SYSTEM_REFERENCE.md) |
| Tracing or changing `CinemaCrewGraph`, `CinemaReviewLoop`, `events.jsonl`, or OTel | [`docs/LANGGRAPH_AND_WORKFLOW_TRACKING.md`](docs/LANGGRAPH_AND_WORKFLOW_TRACKING.md) |
| Changing UI screens, tokens, or navigation in `client/` | [`harness/state/CONTROL_PLANE_UI.md`](harness/state/CONTROL_PLANE_UI.md) |
| Operating RunPod/R2 or Colab Hub | [`docs/RUNPOD_SETUP_AND_SAVINGS.md`](docs/RUNPOD_SETUP_AND_SAVINGS.md) · [`docs/COMPUTE_HUB_GUIDE.md`](docs/COMPUTE_HUB_GUIDE.md) |
| Operating multi-channel OAuth, Shorts Farmer, or Cinema recipes | [`docs/OPERATIONS_MANUAL.md`](docs/OPERATIONS_MANUAL.md) · [`docs/movie_engine.md`](docs/movie_engine.md) · [`docs/studio_catalog_schema.md`](docs/studio_catalog_schema.md) |

**Tracks:** `phone_remote` (P1–P10, `active_next: P6`) and `cinema_studio` (M0–M10, `active_next: M3`) evolve in parallel.

---

## 1. Scope & Zero-Touch Policy
- **Zero-touch core:** Keep existing content generators, video assemblers, renderers, and `shorts_pipeline.py` / `long_video_pipeline.py` control flow unchanged unless the user explicitly asks to modify them. Put verification scripts, sensors, and audit state in `harness/` and `.agents/`.
- **Custom studio:** Keep third-party marketplace skill packs out of `app/`. User-level skills belong under `~/.agents/skills/`; repo-local rules, skills, plans, and hooks belong in `.agents/` (single universal agent directory).

### 1.1 Cinema / Movie carve-out (explicit allow-list)
When working on Cinema, Compute, Control Plane, or RunPod features, agents may add or extend:
- `app/pipelines/movie_pipeline.py`, `app/services/universe/**`, `app/services/cinema/**`, `app/services/production_harness/**`, `app/services/studio_media/**`, `app/services/studio_catalog/**` (**import via `services.studio_catalog.api` only**), `app/services/compute_hub/**`, `app/services/runpod/**`, `app/services/control_plane/**`, `app/services/observability/**`, `app/control_api/**`, `client/`, `config/colab_hub/**`, `config/runpod/**`, `docker/runpod_worker/**`, `notebooks/gpu_hub_worker.ipynb`, `scripts/rclone_hub_sync.sh`.
- Backward-compatible opt-in hooks in `composer.create_video`, voice/cache, `checkpoint`, `image_generator`, `openrouter_video_generator`, `voice_generator`, `topic_store` (audit/CRUD helpers preserving `next_unprocessed_topic` / `mark_topic_processed` semantics), CLI (`universe`, `movie`, `produce`, `catalog`, `hub`, `runpod`, `topics`, `channels`, `runs`), and `app/configs/*.yaml`.

---

## 2. Hard Invariants (Checkable Targets)

- **Compute default (`routing_presets.py`):** Default preset is `budget_batch_runpod` (`llm` & `critic` → `openrouter`; `image`, `video`, `voice`, `lipsync`, `transcribe`, `repair` → `runpod`; FFmpeg → `local`). Precedence is **env override > channel profile > active preset / `compute.routes` > YAML default**. Map unified routes to legacy flags inside `effective_config.py` so every consumer reads one source of truth.
- **RunPod Ephemeral Wallet Safety:** Target **REST API v2 only** (`https://api.runpod.io/v2`). Force `"volumeInGb": 0` on ephemeral pods and always terminate with `DELETE /v2/pods/{id}` (keep `stop_pod()` raising `ValueError` for ephemeral). Keep `auto_launch_pod: False`, `storage_mode: "ephemeral"`, `auto_terminate_on_drain: True`, `max_session_usd: 5.0`, Dead-Man Switch (`should_terminate()`), and `bootstrap.sh` `trap EXIT` DELETE active. Omit OpenRouter/YouTube/OAuth secrets from Pod env and R2/Drive job manifests (`SecretInMailboxError`).
- **Cloudflare R2 & `LocalMailbox`:** R2 is temporary transit only (10 GB free tier, `cleanup_remote=True` post-sync, `skip_if_done=True` for Spot resume). `LocalMailbox` must degrade gracefully to read-only (`self.writable = False`) on `PermissionError` so status polling never throws `500` when `compute_hub/` is root-owned from Docker.
- **Colab Hub (optional free lane):** Zero-tunnel Drive mailbox (`127.0.0.1` inside Colab only), `enqueue_if_offline=False` default, `COLAB_HUB_SKIP_LOCAL_AI=1`. `TPU v5e-1` accepts `llm_batch`/`hello_gpu`/`python_script` only. Default commercial-safe TTS is `qwen3_tts` (Apache 2.0); local laptop XTTS is removed (`xtts_v2` is Colab-only).
- **Per-Channel Credentials (`channel_credentials.py`):** Store credentials strictly inside `output/channels/<CHANNEL>/` (`client_secrets.json`, `youtube_token.json`, `openrouter.key`, `runpod_r2.json` at mode `0600`, optional `env.json`) with read-only `.env`/root fallback. Return redacted presence flags only on `GET`; isolate subprocesses via `build_channel_process_env()`.
- **Vertical Separation & Agentic Boundary:** Keep Shorts and Long deterministic (no LangGraph inside render, no lip-sync, no last-frame chaining; `topic_curator.py` writes Long queue drafts only). Run LangGraph strictly inside Cinema via two checkpointed graphs in `output/cinema_graph.db`:
  - `CinemaCrewGraph` (`thread_id=run_id`): 6 nodes, `interrupt()` Gate A (`Story`).
  - `CinemaReviewLoop` (`thread_id=f"{run_id}:review"`): 7 nodes, `interrupt()` `Repair` gate (`auto_reedit_gpu: False` default), `max_review_passes: 2` hard cap.
  Keep Casting Room chat read-only (`Propose → Confirm → Lock`), protect `authority="creator"` / `pinned` characters, and soft-retire unused `ai_auto` cast (`dormant`/`departed`/`deceased`/`flashback_only`).
- **Cinema Realism & Selective Re-Edit:** Default movies to `zoom_ratio=0.0` (`director_camera_mode=True`), `burn_subtitles=False`, `cinema_only` catalog reuse, `bytedance/seedance-2.5-flash` (`480p` draft default), `I2VRejectedError` pause on HTTP 400 (`allow_t2v_fallback=False`), and provider-aware `provider_cost_gate.py`. Cache both `scene_XXX.png` and `scene_XXX.mp4` in `movie_assembler.py`, regenerating only `dirty_shots`. Apply `$0` CPU edits to `scene_XXX_patched.mp4` without overwriting originals.
- **Observability:** Write secret-free traces to `output/traces/<pipeline>/<run_id>/events.jsonl` across all 3 verticals (7 event types; optional OTel export via `CLAWUPLOAD_OTEL_ENDPOINT`).

---

## 3. Backend Definition of Done (DoD)
1. **TDD first:** Write failing unit/integration tests before implementing new Python logic; make the loop go *red* on the real bug or contract first.
2. **Downward layering (`architecture_fitness.py`):** Imports flow strictly `cli` / `control_api` / `scheduler` → `pipelines` → `services` → `core` / `utils`.
3. **Strict mock boundaries:** Mock external third-party APIs (OpenRouter, YouTube, RunPod, R2) explicitly; exercise real internal business logic and state machines. Remove `OPENROUTER_API_KEY` via `monkeypatch.delenv` in offline-fallback tests so pytest never hits live APIs.
4. **Database hygiene:** Keep `output/clawupload_studio.db` clean (`0` catalog rows) after tests (`tests/conftest.py` isolates test DBs).

---

## 4. Frontend & Visual Definition of Done (DoD)
When editing `client/` or `docs/*.html` dashboards:
1. **ClawUpload brand tokens (`client/src/styles/tokens.css`):** Espresso charcoal (`#141210` canvas, `#1b1917` base, `#23201d` surface, `#2c2824` elevated), parchment ink (`#ede3cf`, `#b5a996`), vermilion signal (`#d9432b` graphics, `#c83a23` AA button fill + `#fff7ea` label, `#eb725c` AA links). Reference CSS variables everywhere — keep zero raw hex/rgb/rgba outside `--token:` definitions (`token_fitness.py` scans both `client/src/**/*.css` **and** `docs/*.html` `<style>` + inline `style=""`).
2. **Layout, motion & states:** 4px spacing scale (`--space-1..7`), `tabular-nums` for metrics/spend/queues, `transform`/`opacity`-only transitions (never `transition: all`), `prefers-reduced-motion`, 8 interactive states (Idle, Hover, Focus-visible, Pressed, Loading, Success, Failure, Disabled).
3. **A11y & offline safety:** Semantic HTML (`<button>`, `<a>`, `<label>`, `<aside>`, `<nav>`), visible `:focus-visible`, `aria-label` on icon buttons, `color-scheme: dark`, zero external CDN or font fetches.

---

## 5. Pre-Commit Verification Gate
Run `bash harness/verify.sh` before finishing any coding task (Ruff, MyPy, client `tsc`, all **9** fitness sensors, full PyTest suite, and Layer 3 CLI smoke checks). Fix every failure before wrapping up. Also run `npm --prefix client run build` whenever `client/` changes. Whenever system structure or behavior changes, sync affected Archify diagrams, Stories, Domain Explainers, `docs/architecture_viewer.html`, and `README.md` per [`.agents/rules/07-clawupload-documentation.mdc`](.agents/rules/07-clawupload-documentation.mdc).
