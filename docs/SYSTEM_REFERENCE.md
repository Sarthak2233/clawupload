# ClawUpload Complete System Reference

Single authoritative reference covering every directory, module, CLI command, REST endpoint, configuration file, credential path, fitness sensor, and run mode on branch **`runpod-compute-plane`**.

> **Interactive companions:** [`docs/architecture_viewer.html`](architecture_viewer.html) (offline branded Atlas hub: **30 interactive Archify diagrams · 30 guided Stories · 9 Domain Explainers**) · [`docs/workflow_tracker.html`](workflow_tracker.html) (live & simulated LangGraph / pipeline node tracker) · [`docs/LANGGRAPH_AND_WORKFLOW_TRACKING.md`](LANGGRAPH_AND_WORKFLOW_TRACKING.md) · Auto-Doc-Sync rule: [`.agents/rules/07-clawupload-documentation.mdc`](../.agents/rules/07-clawupload-documentation.mdc) · Full plain-English AI model catalog in [`README.md`](../README.md#5-every-ai-model-we-use-and-what-it-does)

---

## 1. Prerequisites

| Requirement | Notes |
|---|---|
| **Python 3.11+** (or Docker + Docker Compose) | Use `venv/` locally or `./run.sh` (Docker). |
| **Node.js 20+ / pnpm or npm** | Only to build/dev `client/` PWA (`npm --prefix client run build`). |
| **FFmpeg + `ffprobe`** | Required for assembly, Shorts 180s cap check, last-frame chaining, critic frame extraction, and `$0` CPU edits. |
| **OpenRouter API Key** | Scripts, titles, casting chat, Director Vision Critic, and optional API fallback (`OPENROUTER_API_KEY` or per-channel `openrouter.key`). |
| **YouTube Data API v3 OAuth client** | Desktop OAuth `client_secrets.json` per channel (in **Secrets** UI or `scripts/youtube_oauth_setup.py`). |
| **RunPod API Key + Cloudflare R2** *(optional for Batch GPU)* | Free 10 GB R2 tier (`$0` egress) + scoped `RUNPOD_API_KEY`. Not required for offline/OpenRouter/Colab testing. |
| **Tailscale** *(recommended for remote phone access)* | Keeps `control_api` (`:8080`) private — no public domain or open internet port needed. |
| **Redis** *(only for Shorts Farmer)* | `redis:7-alpine` via Docker Compose for Celery worker + APScheduler loop. |

---

## 2. All Ways to Run the System

| Mode | Exact Command | Port / Output | Best For |
|---|---|---|---|
| **Control API + built PWA (local venv)** | `PYTHONPATH=app venv/bin/python -m control_api.main` | `http://0.0.0.0:8080/app/` | Fast local dev & UI testing |
| **Vite HMR Dev Server** | `cd client && npm run dev` | `http://localhost:5173/app/` (proxies `/v1` → `:8080`) | Frontend development |
| **Docker Compose (API + Redis)** | `docker compose up -d redis control_api` | `:8080` + internal `:6379` | Production CPU VPS |
| **Docker Compose (+ Shorts Farmer)** | `docker compose up -d redis worker scheduler control_api` | Writes `output/scheduler_heartbeat.json` every 15s | Autonomous per-channel Shorts |
| **One-shot CLI via Docker** | `SKIP_BUILD=1 ./run.sh <command>` | Runs `studio <command>` in container | Manual runs & maintenance |
| **Local CLI (no Docker)** | `PYTHONPATH=app venv/bin/python -m cli.main <command>` | Same CLI as `studio` | Fast local scripting |
| **Interactive shell in Docker** | `./run.sh bash` | Container bash | Debugging |
| **RunPod Ephemeral Batch Pod** | `docker/runpod_worker/` (`bootstrap.sh` → `runpod_worker.py`) | R2 mailbox, self-terminates via `DELETE /v2/pods/{id}` | Bulk media, movies, ComfyUI repairs |
| **Colab Batch Hub (opt free lane)** | `notebooks/gpu_hub_worker.ipynb` + `scripts/rclone_hub_daemon.sh` | Google Drive mailbox (`compute_hub/`), zero tunnels | Free `T4` / `TPU v5e-1` runs |
| **Direct ComfyUI (opt)** | External GPU host + `COMFYUI_BASE_URL=http://<host>:8188` | HTTP `/prompt`, `/history`, `/view` | Always-on home GPU rig |
| **Verification Gate** | `bash harness/verify.sh` | Ruff, MyPy, `tsc`, 9 sensors, PyTest, CLI smoke | Every code change |

> **Ownership note (Linux Docker):** If Docker created `compute_hub/` or `output/topics_processed_*.csv` as `root:root`, reclaim ownership before running outside Docker:
> `sudo chown -R "$USER:$USER" compute_hub output/topics_processed_*.csv`
> (`LocalMailbox` safely degrades to read-only `writable=False` so status polling never crashes with `500`.)

---

## 3. Repository & Module Map (Complete)

### Top-Level Directories
| Path | Purpose |
|---|---|
| `app/` | Python backend (strictly layered: `cli/control_api/scheduler` → `pipelines` → `services` → `core/utils`) |
| `client/` | Vite + React + TypeScript PWA (`base: "/app/"`, 12 active screens, Espresso/Cream/Vermilion design system) |
| `config/runpod/` | `profiles.yaml` (`rtx_4090`, `rtx_5090`, `l40s`, `h100_80gb`, `480p`/`720p` rates, 11-stage order) & `workflows/wan_2_2_lightx2v_4step.json` |
| `config/colab_hub/` | `profiles.yaml` (`free_t4`, `free_tpu_v5e1`, `pro_l4`, `pro_a100`, TTS engines) & 4 starter ComfyUI workflow templates |
| `docker/runpod_worker/` | Lean ephemeral RunPod worker (`Dockerfile`, `bootstrap.sh` EXIT self-terminate, `runpod_worker.py` Dead-Man Switch) |
| `notebooks/` | `gpu_hub_worker.ipynb` (6-cell Colab stage-batched worker) |
| `scripts/` | `rclone_hub_sync.sh`, `rclone_hub_daemon.sh`, `youtube_oauth_setup.py`, `start_xtts_api.py`, `sync_diagrams.py` |
| `universes/` | Serialized cinema universe YAML (`universe.yaml`, `characters/`, `locations/`, `series/`, `casting_ledger.yaml`, `casting_sessions/`) |
| `topics/` | Channel-keyed Shorts queues (`shorts_<CHANNEL>.txt`) and niche-keyed Long queues (`long_<NICHE>.txt`) |
| `assets/` | Music beds (`assets/music/<mood>/`), SVG fallback suite (`assets/svg_files/` — 30 Archify-rendered SVGs), interactive Archify HTML bundles, 30 Story briefs, 9 Domain Explainers, & JSON IR sources (`assets/archify/`) |
| `.agents/` | Single universal agent directory (`rules/`, `skills/`, `plans/`, `hooks.json`) — `.cursor/` removed |
| `docs/` | All operator/system docs, brand-tokenized `architecture_viewer.html`, and `workflow_tracker.html` |
| `harness/` | `verify.sh`, 9 fitness sensors, `state/phases.json`, `state/CONTROL_PLANE_UI.md`, `state/CAPABILITY_PAIRING.md` |
| `output/` *(gitignored)* | `channels/<CH>/`, `clawupload_studio.db`, `cinema_graph.db`, `studio_state.json`, `runpod_sessions.json`, `movies/`, `traces/`, `archive/blobs/` |
| `compute_hub/` *(gitignored)* | Temporary mailbox transit root (R2 local mirror / rclone Drive mirror) |

### Backend Packages (`app/`)

| Layer / Package | Key Modules | Responsibility |
|---|---|---|
| `cli/` | `main.py` | Typer CLI (`studio` entrypoint; all commands in §4) |
| `control_api/` | `main.py`, `run_worker.py` | FastAPI `/v1/*` + SPA host + bearer auth + `.env` loader; isolated per-channel subprocess runner |
| `scheduler/` | `main.py`, `scheduler.py`, `schedule_policy.py` | 15s APScheduler sync loop, heartbeat writer, active-window & keep-alive policy |
| `pipelines/` | `base_pipeline.py`, `shorts_pipeline.py`, `long_video_pipeline.py`, `movie_pipeline.py` | Vertical orchestrators (Shorts & Long deterministic; Movie delegates to `ProductionDirector`) |
| `services/audio/` | `voice_generator.py`, `openrouter_tts.py`, `voice_cache.py`, `audio_shaper.py` | Single-engine voice router (`colab_hub:*`, `openrouter:*`, `gtts`), content-hash cache, emotion shaping |
| `services/cinema/` | `beat_sheet_schema.py`, `llm_orchestrator.py`, `casting_director.py`, `sequel_memory.py`, `scene_state.py`, `shot_planner.py`, `prompt_compiler.py`, `continuity_supervisor.py`, `duration_budgeter.py`, `cost_estimator.py`, `provider_cost_gate.py`, `dialogue_audio.py`, `frame_chaining.py`, `lipsync_router.py`, `assembly_mode.py`, `movie_assembler.py`, `edit_notes.py`, `director_critic.py`, `ffmpeg_patcher.py`, `youtube_metadata.py` | Full Cinema stack: Look Bible, Casting Room (`M10`), Sequel Memory (`episode_log.yaml`), Scene State Ledger, DoP coverage, Prompt Compiler, Continuity Supervisor, Provider-Aware Cost Gate, I2V chaining, MuseTalk lip-sync, `dirty_shots` caching, Director Critic, `$0` FFmpeg patcher |
| `services/compute_hub/` | `client.py`, `llm_hook.py`, `models.py` | Zero-tunnel Colab Drive mailbox client (`enqueue_if_offline=False`, `TPU_ALLOWED_TASKS`) |
| `services/content/` | `topic_store.py`, `topic_curator.py`, `script_writer.py`, `script_store.py`, `scene_builder.py`, `youtube_title.py` | Shorts/Long topic queues + audit/CRUD, optional upstream Long Curator (`P10`), LLM scripting & scene splitting |
| `services/control_plane/` | `routing_presets.py`, `effective_config.py`, `channel_playlists.py`, `graph_inspector.py`, `setup_status.py`, `studio_status.py`, `channel_discovery.py`, `run_registry.py`, `vertical_cost_estimator.py` | Unified 4-preset / 8-task routing compiler, per-channel playlist overrides, read-only LangGraph inspector (`mode=ro`), allowlist + provenance, 4-tab Settings schema, live pricing estimator |
| `services/media/` | `audio_generator.py`, `image_generator.py`, `image_prompts.py`, `music_selector.py` | Music bed overlay, scene still generation with hub/catalog hooks, mood classifier |
| `services/observability/` | `run_trace.py` | Secret-free JSONL event writer (`output/traces/<pipeline>/<run_id>/events.jsonl`) + optional OTel mirror |
| `services/production_harness/` | `director.py`, `crew_graph.py`, `review_loop.py`, `approvals.py`, `brief_compiler.py`, `capability_resolver.py`, `continuity_profile.py`, `infra_health.py`, `manifest.py`, `screenplay.py`, `qc/{repair,runtime_qc,shot_reviewer,vision_critic}.py` | Movie orchestration, `CinemaCrewGraph` (6 nodes), `CinemaReviewLoop` (7 nodes), human gates, VCE pairing, QC |
| `services/queue/` | `tasks.py` | Celery app (`REDIS_URL`) running `run_shorts_pipeline_task` |
| `services/runpod/` | `api_client.py`, `batch_planner.py`, `r2_mailbox.py`, `producer_bridge.py`, `watchdog.py` | REST v2 client (`volumeInGb=0`), `rtx_5090` + `480p`/`720p` planner, R2/read-only `LocalMailbox`, enqueue/sync bridge, atomic watchdog (`output/runpod_sessions.json`) |
| `services/storage/` | `channel_credentials.py`, `metadata_store.py` | Single per-channel credential store (`output/channels/<CH>/`, `0600` RunPod/R2 JSON), env isolation |
| `services/studio_catalog/` | `api.py`, `catalog.py`, `ports.py`, `domain/`, `application/{blobs,cinema,publish}/`, `backends/{from_dsn,memory,sqlite}/`, `migrations/001..003.sql` | Dual-vertical SQLite catalog (`publish_reuse` vs `cinema_only`), SHA-256 `media_blobs` archive |
| `services/studio_media/` | `protocol.py`, `router.py`, `openrouter.py`, `colab_hub.py`, `comfyui.py`, `comfyui_client.py`, `placeholder.py` | Unified visual backends (ComfyUI HTTP `/prompt` `/history` `/view`, OpenRouter, Colab Hub, Placeholder) |
| `services/universe/` | `schema.py`, `registry.py`, `series.py`, `memory.py`, `portrait.py`, `location_plate.py`, `voice_seed.py`, `voice_fallback_resolver.py` | Universe/LookBible/SoundBible YAML CRUD, auto canon packs, location plates, `Qwen3-TTS VoiceDesign` seeds |
| `services/video/` | `composer.py`, `effects.py`, `frame_geometry.py`, `openrouter_video_generator.py`, `subtitles.py`, `video_models_probe.py` | Shared MoviePy/FFmpeg video composer, I2V `frame_images`, burned captions (Shorts only), live video model probe |
| `services/youtube/` | `auth.py`, `oauth_connect.py`, `playlist_manager.py`, `scopes.py`, `uploader.py` | Multi-channel OAuth refresh/connect, playlist organization, YouTube Data API v3 uploader |
| `core/` | `config.py`, `constants.py`, `logger.py`, `state.py` | YAML loader, channel-scoped paths, logging, atomic `StudioState` (`output/studio_state.json`) |
| `utils/` | `audio_options.py`, `checkpoint.py`, `long_scene_options.py`, `openrouter.py`, `openrouter_pricing.py`, `parallel.py`, `retry.py`, `run_cleanup.py` | Live OpenRouter pricing discovery (30m cache), checkpoints, retries, temp cleanup |

### Frontend (`client/src/`)
12 active screens mounted under `/app`:
- **`/` (`StatusScreen`):** Quick-create cards, readiness chips, `EffectiveModelMap`, recent runs + `TraceDrawer`.
- **`/topics` (`TopicsScreen`):** `?tab=shorts|long|curator` queue CRUD + AI Long Topic Curator (`P10`).
- **`/produce` (`ProduceScreen`):** `?pipeline=shorts|long` launch studio + `CostBreakdownCard` + run trace.
- **`/cinema` (`CinemaScreen`):** `?tab=cast|room|launch|runs` (`CastModelsTab`, `CastingRoomPanel`, `LaunchEpisodeTab`, `MovieRunsTab` with Provider-Aware Cost Gate + **Director Review & Surgical Re-Edit**).
- **`/guide` (`GuideScreen`):** Searchable operator handbook with live readiness dots.
- **`/more/health` (`HealthScreen`):** `FarmerTimerPanel`, `RunPodBatchPanel`, Colab Hub status, voice/capabilities, temp cleanup.
- **`/more/config` (`ConfigScreen`):** **4 clean tabs** (`Compute & Routing` with `ComputeRoutingPanel` + collapsed Advanced drawer, `Voice & Audio`, `Content Defaults`, `Uploads & Safety`) + `Playlists`.
- **`/more/secrets` (`SecretsScreen`):** Per-channel `YoutubeConnectPanel`, `RunPodSecretsCard` (RunPod + R2), `NewChannelSetupPanel`.
- **`/more/setup` (`SetupScreen`), `/settings` (`SettingsScreen`), `/more` (`MoreScreen`), pre-auth (`SignInScreen`).**
- **Topbar (`AppShell`):** Live RunPod pill (`GPU: OFF ($0/hr)` / `STOP NOW`, polls `/v1/runpod/status` every 20s), channel switcher, `⌘K` search (`CommandSearchModal`), `?` welcome guide (`StudioGuideModal`).

---

## 4. CLI Command Reference (`./run.sh <cmd>` or `studio <cmd>`)

- **Top-level:** `list <playlists|channels|niches>`, `run`, `produce --brief`, `worker`, `setup`, `status`
- **`config`:** `get [key]`, `set <key> <value>`, `reset`
- **`channels`:** `list`, `activate <CH>`, `claim --channel <CH> [--universe <U>] [--movie-run <U/ID>] [--long-niche <N>]`
- **`topics`:** `list`, `audit`, `add`, `edit`, `delete`, `unmark`, `long-list`, `long-add`, `long-curate`
- **`scheduler`:** `status`, `enable`, `disable`, `configure`
- **`movie`:** `estimate`, `approve`, `resume`, `review`, `approve-repair`
- **`runs`:** `list`, `trace --run-id <id>`
- **`universe`:** `list`, `show`, `init [--channel] [--story-mode] [--planned-episodes]`, `series add`, `character <add|canon-pack|voice-generate>`, `location <list|add|plate>`, `cast <list|policy|retire|chat|lock>`, `plot <list|add|resolve>`
- **`catalog`:** `publish-stats`, `cinema-stats`
- **`hub`:** `status`, `clean`, `stop`, `resume`, `export`, `ingest`
- **`runpod`:** `status`, `plan`, `launch`, `stop`, `enqueue [--dirty-only]`, `sync [--keep-remote]`
- **`diagrams`:** `sync`, `status`

---

## 5. Control API Endpoints (`app/control_api/main.py`)

All `/v1/*` routes require `Authorization: Bearer <CONTROL_API_BEARER_TOKEN>` except `GET /v1/health`. Static SPA serves `/` and `/app/*`.

- **Health & Meta:** `GET /v1/health`, `/v1/status`, `/v1/studio/capabilities`, `/v1/setup`, `/v1/compute-hub/status`, `/v1/voice`, `/v1/voice/models`, `/v1/pricing/estimate`, `/v1/diagrams`, `POST /v1/diagrams/sync`, `POST /v1/maintenance/cleanup`
- **Config & Scheduler:** `GET /v1/config/fields`, `/v1/config`, `/v1/config/effective`, `PATCH /v1/config`, `POST /v1/config/reset`, `GET/POST/PUT /v1/scheduler`, `PUT /v1/scheduler/global`
- **Channels & Secrets:** `GET/POST /v1/channels`, `PUT /v1/channels/active`, `GET /v1/channels/{ch}/credentials`, `PUT/DELETE /v1/channels/{ch}/env[/{key}]`, `PUT /v1/channels/{ch}/oauth-client`, `PUT /v1/channels/{ch}/openrouter`, `PUT/DELETE /v1/channels/{ch}/runpod`, `PUT/DELETE /v1/channels/{ch}/r2`, `POST /v1/channels/{ch}/youtube/connect`, `POST /v1/channels/{ch}/youtube/complete`
- **Catalog & Topics:** `GET /v1/catalog/{channels,niches,playlists,music}`, `PUT /v1/catalog/playlists/{kind}/{key}`, `GET /v1/{publish,cinema}/catalog/stats`, `GET/POST /v1/topics`, `PATCH/DELETE /v1/topics/{hash}`, `POST /v1/topics/{hash}/unmark`, `GET/POST /v1/topics/long`, `POST /v1/topics/long/curate`
- **Runs & Traces:** `GET/POST /v1/runs`, `GET /v1/runs/{run_id}`, `GET /v1/runs/{run_id}/trace`
- **Cinema, Casting & Review:** `GET/POST /v1/cinema/universes`, `GET /v1/cinema/universes/{u}`, `GET /v1/cinema/universes/{u}/episodes`, `POST /v1/cinema/universes/{u}/extend`, `POST .../{series,characters,locations}`, character `portrait`/`canon-pack`/`voice-seed`/`model/approve`/`status`/`assets/{file}`, location `plate`, `casting/{ledger,policy,sessions,sessions/{sid},sessions/{sid}/message,lock}`, `plot-mandates[/{id}]`, `GET /v1/movie/estimate`, `GET/POST /v1/movie/runs`, `GET /v1/movie/runs/{u}/{id}`, `PUT .../script`, `POST .../release`, `GET .../edit-notes`, `POST .../{approve,resume,review,approve-repair}`
- **Workflows & Diagrams:** `GET /v1/workflows/runs`, `GET /v1/workflows/{run_id}/graph`, `GET /v1/diagrams`, `GET /v1/diagrams/{filename}` (bearer-gated)
- **RunPod:** `GET /v1/runpod/{status,plan,history}`, `POST /v1/runpod/{launch,stop,sync,enqueue}`

---

## 6. Unified Config, Presets & Credential Precedence

- **Setting precedence:** `env override > channel_profiles.<CH> > active preset / compute.routes > global StudioState > YAML default`
- **4 Compute Presets (`routing_presets.py`):** `budget_batch_runpod` (default), `api_only_openrouter`, `free_colab`, `custom`
- **8 Routed Tasks:** `llm`, `critic`, `image`, `video`, `voice`, `lipsync`, `transcribe`, `repair`
- **RunPod GPUs (`config/runpod/profiles.yaml`):** `rtx_4090` (24 GB, `~\$0.34/hr` Spot), `rtx_5090` (32 GB, `~\$0.69/hr` Spot, `cu128+`), `l40s` (48 GB, `~\$0.79/hr` Spot), `h100_80gb` (80 GB, `~\$1.99/hr` Spot). Split `480p`/`720p` Wan 2.2 4-step timings.
- **Credential fallback (`output/channels/<CH>/`):**
  - RunPod: `runpod_r2.json` (`0600`) → `env.json` → global `.env`
  - R2 (per field): `runpod_r2.json` → `env.json` → global `.env`
  - OpenRouter: `openrouter.key` → `channel_credentials.json` → global `.env`
  - YouTube OAuth: `client_secrets.json` / `youtube_token.json` → `channel_credentials.json` → `YOUTUBE_ACCESS_TOKEN_JSON_<CH>` → root file

---

## 7. Verification Gate & 9 Fitness Sensors (`harness/verify.sh`)

1. **Layer 1:** Ruff, MyPy, client `tsc --noEmit`, and all 9 sensors:
   - `architecture_fitness.py` (downward layering)
   - `token_fitness.py` (CSS variables & no `transition: all` in `client/src/**/*.css` + no raw hex/rgb outside `--token:` in `docs/*.html`)
   - `catalog_fitness.py` (single `api.py` boundary, `cinema_only` isolation, `AGENTS.md` §1.1)
   - `canon_yaml_fitness.py` (`universes/_example/universe.yaml`)
   - `episode_standards_fitness.py` (episode bands & `prompts.yaml` templates)
   - `pairing_fitness.py` (VCE pairing registry & API route)
   - `compute_hub_fitness.py` (no tunnels/secrets, `enqueue_if_offline=False`, `zoom_ratio=0.0`, tracing invariants)
   - `runpod_safety_fitness.py` (REST v2 only, `volumeInGb=0`, secret blocklist, Dead-Man Switch, `DELETE` trap, safe defaults)
   - `client_fitness.py` (required PWA files, nav layout, no `JSON.stringify` in primary screens)
2. **Layer 2:** Full `pytest` suite (`372 passed`, isolated temp catalog DBs & temp `CLAWUPLOAD_TOPICS_DIR`).
3. **Layer 3:** CLI `status` and `list playlists` smoke checks.

---

## 8. Known Honest Pre-Deploy / Wiring Notes

- **`docker/runpod_worker/runpod_worker.py`:** `whisper_transcribe` and `COMFYUI_BASE_URL` HTTP dispatch are wired; `ComfyUI` + `LightX2V` + `qwen-tts` + `MuseTalk` + `RIFE` packages must be installed inside your custom `runpod.worker_image` (`cu128+` for `RTX 5090`) before live GPU runs.
- **`director.py` / `crew_graph.py`:** `expand_shots_with_dop()` and `audit_continuity(state_ledger=...)` exist in `services/cinema/` and are unit-tested, ready to be switched on in place of `build_shot_list()`.
- **`run_trace.py`:** `_summarize_events()` counts `cache`, `colab_hub`, `openrouter`, `gtts`, and `musetalk`; dedicated `runpod` summary counts and explicit LangGraph `graph_node` transition events are clean next enhancements for live tracking.
- **Movie YouTube upload:** Artifacts output locally to `output/movies/<U>/<run_id>/`; upload + episode ledger remains open in `phases.json` (`M3`).
