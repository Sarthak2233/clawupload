# ClawUpload — Full System Design

> **From**: Single-file shorts bot  
> **To**: Multi-format automated YouTube content studio with CLI, FastAPI Control API, unified Tailscale PWA, per-channel Shorts Farmer, studio catalog, and optional cinema harness

**Phase truth:** [`harness/state/phases.json`](harness/state/phases.json) · **Vertical map:** [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) · **UI contract:** [`harness/state/CONTROL_PLANE_UI.md`](harness/state/CONTROL_PLANE_UI.md) · **Operator commands:** [`docs/OPERATIONS_MANUAL.md`](docs/OPERATIONS_MANUAL.md)

---

## 1. System Overview

ClawUpload generates and uploads YouTube content across **Shorts**, **Long-form**, and an experimental **Movie / Universe** cinema track. It combines a CLI control plane (`app/cli`), a FastAPI Control API (`app/control_api`), and a responsive Vite + React + TypeScript PWA (`client/`) served over Tailscale.

### Core Components
- **Control Plane (CLI + API + PWA):**
  - `app/cli` (`./run.sh …` → `studio …`) for directed runs, `topics` audit/CRUD, `channels`, `universe`, `catalog`, `movie`, `produce`, `config`, `scheduler`, and `diagrams`.
  - `app/control_api` (FastAPI + Uvicorn, bearer auth required by default) exposing `/v1/*` and serving built `client/dist` at `/app/`. `main()` runs `load_dotenv_file()` (`os.environ.setdefault`, stripping matching quotes) so direct venv launches pick up `.env` without overriding explicit shell or Docker Compose variables.
  - `client/` PWA studio remote (`Home`, `Topics`, `Produce`, `Cinema`, `More` → `Setup` [read-only readiness checklist], `Health & Farmer`, `Config`, `Secrets` [single channel/credential manager], `Connection`). Sign-In probes fast `/v1/channels` and surfaces the exact server `401` detail.
  - `studio setup [--channel CH]` in `app/cli/main.py` reuses `build_setup_checklist()` from `services/control_plane/setup_status.py` so CLI and `GET /v1/setup` share one source of truth.
- **Isolated Per-Channel Execution:**
  - `app/services/control_plane/run_worker.py` runs each Shorts or Long job in its own subprocess with `build_channel_process_env(channel)` and `CLAWUPLOAD_CHANNEL_SCOPE=<CHANNEL>`.
  - `temp/channels/<CH>/`, `output/channels/<CH>/{shorts,long,voice_cache}/`, `output/playlist_cache.json` (keyed by channel), and `StudioState` (`channel_profiles.<CH>`, `scheduler.channels.<CH>`) keep concurrent channels isolated.
- **Per-Channel Shorts Farmer:**
  - `app/scheduler/schedule_policy.py` validates interval (>= 15 min) or cron, active window (midnight wrap + IANA TZ + days), keep-alive (`manual` / `duration` / `until`), and daily cap.
  - `app/scheduler/main.py` runs a persistent 15s control loop writing `output/scheduler_heartbeat.json` even when disabled (strictly user-controlled, zero auto-enabling).
- **Pipeline Engines:**
  - `ShortsPipeline` (`shorts_idea`): topic file (`topics/shorts_<CHANNEL>.txt`) or `--topic` override → 9:16 with burned-in subtitles, capped at **180s** (3 min).
  - `LongVideoPipeline` (`long_idea`): niche-driven, universally available to any channel → 16:9 / 1920×1080 without burned-in subtitles, auto YouTube title.
  - `MoviePipeline` (`movie_16x9` / `movie_9x16`): `universes/` YAML + `ProductionDirector` (`app/services/production_harness/`) with `Story` / `CanonRefs` / `Board` / `Picture` approvals, QC, and bounded repair. Local `final.mp4` output; YouTube movie upload is not shipped yet (see [`docs/movie_engine.md`](docs/movie_engine.md)).
- **Shared Media Spine (`app/services/studio_media/`):** Unified visual backend protocol (`openrouter`, `placeholder`, optional `comfyui` for `full` continuity mode). Publish generators (`image_generator`, `openrouter_video_generator`) share the same OpenRouter backend.
- **Studio Catalog (`app/services/studio_catalog/`):** `output/clawupload_studio.db` + `output/archive/blobs/`. Strict vertical-local reuse: `PublishReuseService` (`publish_generations`, cross-channel exact then similar prompt) vs `CinemaCanonReuseService` (`cinema_generations`, universe-scoped). Always import via `services.studio_catalog.api`.
- **State & Credentials:**
  - Runtime knobs & per-channel farmer profiles: `output/studio_state.json` (atomic writes via temp file + `os.replace`). Control-plane run history (`output/control_runs.json`) supports `CLAWUPLOAD_CONTROL_RUNS_PATH` so tests never pollute live history.
  - **Single credential store:** `output/channels/<CHANNEL>/` (`client_secrets.json`, `youtube_token.json`, `openrouter.key`, optional `env.json`) with read-only fallback to `.env` suffix keys and root `youtube_token_<CHANNEL>.json` / `client_secrets.json`. `env.json` blocks overriding server/control vars (`CONTROL_API_BEARER_TOKEN`, `PATH`, `HOME`, `CLAWUPLOAD_CHANNEL_SCOPE`, etc.).
  - Dynamic runtime credential switching: OpenRouter and YouTube helpers read `os.environ` per call so channel switches apply immediately.
  - Shorts/Long pipelines remain zero-touch and do not honor `runtime_overrides.dry_run` to skip upload (only `MoviePipeline` supports `--dry-run` planning).

---

## 2. Target Architecture

![ClawUpload System Overview](assets/svg_files/system_overview.svg)

See interactive diagram viewer in [`docs/architecture_viewer.html`](docs/architecture_viewer.html) (10 SVGs synced via `scripts/sync_diagrams.py`).

---

## 3. Configuration Hierarchy

1. **Per-Channel Credentials (`output/channels/<CHANNEL>/`):** Single folder store managed by `channel_credentials.py` (`client_secrets.json`, `youtube_token.json`, `openrouter.key`, optional `env.json`), with read-only fallback to `.env` / root token / root client file.
2. **Environment (`.env`):** Optional fallback keys, `CONTROL_API_*`, `CLAWUPLOAD_ACTIVE_CHANNEL`, `XTTS_SERVICE_URL`, `CLAWUPLOAD_CINEMA_*`.
3. **Dynamic State (`output/studio_state.json`):** Global defaults, `channel_profiles.<CH>` overrides, and `scheduler.channels.<CH>` farmer profiles (managed via CLI `studio config|scheduler` or PWA **Config** / **Health & Farmer**).
4. **Playlist Routing (`app/configs/playlists.yaml`):** Shorts channels → playlists and Long niches → playlists (editable in PWA **Config → Playlist profiles**).
5. **Model Capabilities (`app/configs/model_capabilities.yaml`):** OpenRouter image/video pairing matrix for Visual Continuity Engine (`off` / `lite` / `full`).
6. **Technical Defaults (`app/configs/pipelines.yaml`):** Fixed resolution, fps, codecs, scene caps (`shorts_idea` max 180s, `long_idea`, `movie_16x9`, `movie_9x16`), and catalog reuse policy (`cinema_reuse.mode: cinema_only`).

---

## 4. Operational Workflows

- **CLI (Docker wrapper):** `SKIP_BUILD=1 ./run.sh status`, `./run.sh topics audit --channel TOPICSDIGEST`, `./run.sh run --pipeline shorts --channel TOPICSDIGEST --from-file`, `./run.sh scheduler configure --channel TOPICSDIGEST …`, `./run.sh produce --brief "…"`, `./run.sh movie approve …`
- **Phone / Desktop PWA (Tailscale):** `docker compose up -d redis worker scheduler control_api` after `cd client && npm run build`, then open `http://<vps-magicdns>:8080/app/`.
- **Verification Gate:** `bash harness/verify.sh` (Layer 1: Ruff, MyPy, `client` `tsc --noEmit`, 7 fitness sensors; Layer 2: pytest; Layer 3: CLI smoke checks).

---

## 5. Deployment Topology (CPU VPS + Colab Batch Hub + OpenRouter Failover)

See [`assets/svg_files/distributed_gpu_topology.svg`](assets/svg_files/distributed_gpu_topology.svg):
- **Phone / Desktop Browser** ↔ Tailscale ↔ **CPU VPS (Docker Compose: `control_api :8080`, `redis`, `worker`, `scheduler`, `clawupload`)** ↔
  - **`rclone` mailbox (`./compute_hub` ↔ `MyDrive/ai-compute-hub/`, excluding `models/**`)** ↔ **On-Demand Google Colab GPU (`gpu_hub_worker.ipynb`, `127.0.0.1`, no tunnels)** — Tier 1
  - **Direct OpenRouter API + CPU `gTTS`** — Tier 2 automatic failover whenever Colab is offline/stale/failed/timed out (`COLAB_HUB_SKIP_LOCAL_AI=1` skips local AI model probes by default).
- **Optional Laptop Coding Agent (`googlecolab/colab-mcp`):** Lives only on the developer laptop to launch/debug Colab browser sessions—never installed on the headless VPS.

---

## 6. Evolution History
- **v1 → v2:** Modular service-oriented architecture, `StudioState`, Typer/Rich CLI, unified Shorts topic-file pipeline (`shorts_idea`, shared `composer.create_video`, 180s cap).
- **Cinema track (M0–M7):** `studio_catalog` dual-vertical DB, `universes/` YAML registry, `movie_pipeline`, `production_harness` (`ProductionDirector`, approvals, QC, repair), Visual Continuity Engine (`CapabilityResolver`), and `studio_media` backend consolidation.
- **Phone remote track (P1–P8) + Isolation & Farmer upgrade:** `studio topics` CLI, FastAPI Control API, redesigned Vite+React+TS PWA in `client/`, single per-channel folder credential store (`output/channels/<CHANNEL>/`), isolated subprocess worker (`run_worker.py`), and per-channel Shorts Farmer timer/window/keep-alive scheduler.
