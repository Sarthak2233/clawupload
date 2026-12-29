# ClawUpload — Automated YouTube Content Studio

ClawUpload is a containerized, AI-driven pipeline that creates and uploads YouTube videos. It features a **Dynamic Control Plane** (Studio CLI, FastAPI Control API, and responsive Tailscale PWA in `client/`) for real-time orchestration of **Shorts**, **Long-form**, and an experimental **Movie / Universe** cinema track, with XTTS voice cloning, **studio catalog** asset reuse, `studio_media` visual backends, per-channel Shorts Farmer timers, and automatic playlist organization.

**Roadmap:** [`harness/state/phases.json`](harness/state/phases.json) (phone remote P1+ vs cinema M0–M7). Product vision: [`docs/PRODUCT_LENS.md`](docs/PRODUCT_LENS.md). **Vertical map:** [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md). **UI contract:** [`harness/state/CONTROL_PLANE_UI.md`](harness/state/CONTROL_PLANE_UI.md). Cinema MVP: [`docs/movie_engine.md`](docs/movie_engine.md).

---

## Architecture

![ClawUpload System Overview](assets/svg_files/system_overview.svg)

See the full interactive set of 10 synced diagrams in [`docs/architecture_viewer.html`](docs/architecture_viewer.html).

---

## Pipeline Modes

| Mode | Trigger | Inputs / Topics | Visuals | Voice | Target Channel & Organization |
|------|---------|-----------------|---------|-------|-------------------------------|
| **Shorts (`shorts_idea`)** | `./run.sh run --pipeline shorts --channel TOPICSDIGEST --from-file` | `topics/shorts_<CHANNEL>.txt` via `topic_store`, or `--topic` override | Hybrid stills + silent clips (9:16, burned subs) | XTTS or gTTS | Selected channel, auto-playlist matched by channel |
| **Long-form (`long_idea`)** | `./run.sh run --pipeline long --niche philosophy` | AI topic generator (niche-based) or `--topic` | Hybrid: silent clips + images (16:9, no burned subs) | XTTS with emotion/pace | Selected channel, auto-playlist matched by niche |
| **Movie (`movie_16x9` / `movie_9x16`)** | `./run.sh run --pipeline movie …` or `./run.sh produce --brief "…"` | `universes/` + premise flags | `studio_media` stills/clips → shared composer | Shared voice path | **No movie upload yet** — artifacts under `output/movies/` |

**Key Highlights:**
- **Single Per-Channel Credential Store:** Every channel stores its credentials strictly inside `output/channels/<CHANNEL>/` (`client_secrets.json`, `youtube_token.json`, `openrouter.key`, optional `env.json`) with read-only fallback to `.env` suffix keys and root token/client files.
- **Full Per-Channel Isolation:** Switching the active channel switches credentials, topics, playlist cache (`output/playlist_cache.json`), studio settings (`channel_profiles.<CH>`), Shorts Farmer timer/window/keep-alive (`scheduler.channels.<CH>`), and subprocess temp/output dirs (`CLAWUPLOAD_CHANNEL_SCOPE`). Concurrent runs for different channels execute without clobbering.
- **Per-Channel Shorts Farmer:** Strictly user-controlled (`enabled: false` globally and per channel, `keep_alive.mode: "manual"` with no auto-enable or hidden auto-stop). Configure intervals, cron, active time window (including midnight wrap), days, timezone, duration/stop-at keep-alive, and daily cap from either the PWA (**Health & Farmer**) or CLI (`scheduler configure`).
- **Control API + Unified PWA (`client/`):** FastAPI `control_api` serves `/v1/*` and the Vite + React + TypeScript PWA at `/app/` over Tailscale (`Home`, `Topics`, `Produce`, `Cinema`, `More` → `Setup`, `Health & Farmer`, `Config`, `Secrets`, `Connection`).
- **Shared Composer & Catalog:** Shorts and Long share `composer.create_video`; `output/clawupload_studio.db` indexes publish + cinema generations for vertical-local reuse ([`docs/studio_catalog_schema.md`](docs/studio_catalog_schema.md)).

---

## How to Run Every Part of ClawUpload

### 1. Prerequisites & Environment

- **Required:** Docker + Docker Compose (or Python 3.11+ venv for local dev), Node.js 20+ / npm (for building `client/`), an [OpenRouter](https://openrouter.ai/keys) key, and a Google Cloud project with **YouTube Data API v3** enabled + an OAuth **Desktop** client (`client_secrets.json`).
- **Configure `.env`:**
  ```bash
  cp .env.example .env
  # Fill in:
  #   OPENROUTER_API_KEY=...
  #   CONTROL_API_BEARER_TOKEN=<strong-random-password>
  #   YOUTUBE_ACCESS_TOKEN_JSON_<CHANNEL>=...   # optional fallback; primary store is output/channels/<CHANNEL>/
  #   XTTS_SERVICE_URL=http://<laptop-magicdns>:8020  # optional; falls back to gTTS if offline
  ```
- **Prepare assets:**
  - Background music under `assets/music/<mood>/` (`.mp3` / `.wav` / `.m4a` / `.ogg`).
  - Topic queues at `topics/shorts_<CHANNEL>.txt` (one idea per line; optional `| images=4`).
  - Optional XTTS reference WAV under `voices/`.

### 2. YouTube OAuth Setup (Two Options)

- **Option A — From the PWA (Recommended for multi-channel VPS):** Open **More → Secrets**, click **Create channel**, upload that account's `client_secrets.json`, click **Connect YouTube**, complete Google login, paste the redirected URL/code, and optionally save a channel-specific OpenRouter key or `env.json` overrides. Use **More → Setup** (or `./run.sh setup --channel <CH>`) to verify readiness.
- **Option B — Standalone Local Script:**
  ```bash
  PYTHONPATH=app python scripts/youtube_oauth_setup.py -c TOPICSDIGEST
  ```
  Saves `youtube_token_TOPICSDIGEST.json` (gitignored); migrate or place inside `output/channels/TOPICSDIGEST/` along with `client_secrets.json` (the app also migrates fallback root/env credentials automatically on first channel load).

### 3. Control API (Backend Server)

- **Docker Compose (recommended):**
  ```bash
  cd client && npm install && npm run build && cd ..
  docker compose up -d redis control_api
  # Verify health:
  curl http://127.0.0.1:8080/v1/health
  ```
- **Local Python venv (development):**
  ```bash
  source venv/bin/activate
  PYTHONPATH=app python -m control_api.main
  ```
  Runs on `http://0.0.0.0:8080` (configurable via `CONTROL_API_HOST` / `CONTROL_API_PORT`). `main()` auto-loads missing keys from `.env` via `load_dotenv_file()` (stripping matching quotes, never overriding explicit shell or Docker Compose env vars). All routes except `/v1/health` and `/app/*` require `Authorization: Bearer <CONTROL_API_BEARER_TOKEN>`.
  - If `CONTROL_API_BEARER_TOKEN` is missing on the server, the Sign-In screen displays the server's exact `401` detail (`CONTROL_API_BEARER_TOKEN is required`).
  - App startup and Sign-In probe fast `GET /v1/channels` so the shell opens immediately; `Home` and `Health & Farmer` still wait ~3.9s on `/v1/status` when an offline XTTS URL times out.

### 4. Web / Phone PWA (`client/`)

- **Production build (served by Control API at `/app/`):**
  ```bash
  cd client && npm install && npm run build
  ```
  Then open `http://<vps-magicdns>:8080/app/` (or `http://127.0.0.1:8080/app/` locally) and unlock with your `CONTROL_API_BEARER_TOKEN`.
- **Vite dev server (hot reload, proxies `/v1` → `127.0.0.1:8080`):**
  ```bash
  cd client && npm run dev
  ```
- **Install on iPhone / Android over Tailscale:** Connect the device to the same Tailnet, open `http://<vps-magicdns>:8080/app/`, and tap **Share → Add to Home Screen** (manifest + icons included).

### 5. Running Pipelines via CLI (`./run.sh`)

Prefix fast commands with `SKIP_BUILD=1` to skip rebuilding the Docker image on every run:

```bash
# Status, readiness & discovery
SKIP_BUILD=1 ./run.sh setup --channel TOPICSDIGEST
SKIP_BUILD=1 ./run.sh status
SKIP_BUILD=1 ./run.sh list playlists
SKIP_BUILD=1 ./run.sh list channels
SKIP_BUILD=1 ./run.sh list niches
SKIP_BUILD=1 ./run.sh channels list
SKIP_BUILD=1 ./run.sh channels activate TOPICSDIGEST

# Shorts (next pending topic from queue)
./run.sh run --pipeline shorts --channel TOPICSDIGEST --from-file

# Shorts (custom topic + prompt + media counts)
./run.sh run --pipeline shorts --channel TOPICSDIGEST \
  --topic "What if Earth's oceans disappeared for 24 hours?" \
  --prompt-override "$(cat ./script.txt)" \
  --num-images 4 --num-videos 2

# Topic queue CRUD
SKIP_BUILD=1 ./run.sh topics audit --channel TOPICSDIGEST
SKIP_BUILD=1 ./run.sh topics add --channel TOPICSDIGEST --text "New idea | images=3"

# Long-form (playlist chosen by --niche, independent of channel)
./run.sh run --pipeline long --channel TOPICSDIGEST --niche philosophy
./run.sh run --pipeline long --channel TOPICSDIGEST --niche simulation \
  --prompt-override "Tell the story of the 1930s simulation experiment."

# Movie / Universe cinema track (local artifact output, no upload yet)
./run.sh universe list
./run.sh produce --brief "A quiet lighthouse discovers a second moon"
./run.sh movie approve --universe MY_U --run-id <id> --stage Story
./run.sh catalog publish-stats
./run.sh catalog cinema-stats
```

### 6. Shorts Farmer (Autonomous Per-Channel Timer Stack)

Autonomy is **strictly user-controlled** and **disabled by default** (`scheduler.enabled: false`, every channel `enabled: false`, `keep_alive.mode: "manual"`). No channel auto-enables and no hidden auto-stop applies unless you choose a duration or stop-at timestamp.

```bash
# Start Redis, Celery worker, persistent scheduler loop, and Control API
docker compose up -d redis worker scheduler control_api

# Option A — Configure from the PWA:
#   Open Health & Farmer → select channel in header → set interval/cron,
#   optional active window & daily cap, keep-alive mode → Save → turn on Global switch.

# Option B — Configure from the CLI:
./run.sh scheduler status --channel TOPICSDIGEST
./run.sh scheduler configure --channel TOPICSDIGEST --interval 180 --window 09:00-21:00 --days mon,tue,wed,thu,fri --tz UTC --keep-alive manual --max-per-day 2
./run.sh scheduler enable --channel TOPICSDIGEST
./run.sh scheduler enable   # global master kill-switch (required for any channel to fire)

# Pause one channel or stop everything immediately:
./run.sh scheduler disable --channel TOPICSDIGEST
./run.sh scheduler disable
```

The scheduler container stays alive and writes `output/scheduler_heartbeat.json` every 15s even when disabled (no crash-looping). Each scheduled job executes in an isolated per-channel subprocess via `run_worker.py`.

### 7. Compute Policy: Dual-Budget Colab Hub ↔ OpenRouter (Zero Local AI)

See the plain-English guide: **[`docs/COMPUTE_HUB_GUIDE.md`](docs/COMPUTE_HUB_GUIDE.md)**.

By default (`enqueue_if_offline=False`, **no orphan pending jobs**), **4 boolean toggles** (`compute_hub.route.{llm,image,video,voice}` in **More → Config**) switch each task independently between **Colab Hub** and **budget OpenRouter / `gTTS`**. Precedence: **non-empty env var > `StudioState` > default**.

1. **Free Tier (`T4` 15 GB / `TPU v5e-1` 16 GB HBM):** `gpu_hub_worker.ipynb` auto-detects hardware and runs **stage-batched VRAM unloading** (`qwen3:8b`, `SDXL-Lightning` / `FLUX-Q4`, **`Qwen3-TTS` Apache 2.0** or `Kokoro-82M`). `TPU v5e-1` runs `llm_batch` only; media/audio follows `tpu_media_policy` (`openrouter` or `defer_to_t4`).
2. **Pro / Ultra (`L4` 24 GB / `A100` 40–80 GB):** Automatically upgrades to `qwen3:14b`, `FLUX FP8`, `Wan 2.1/2.2 14B` GGUF/FP8, `Qwen3-TTS 1.7B` / `Zonos`, and LoRA training.
3. **Auto-Failover & Safety:** Offline/failed/timeout fails straight over to budget OpenRouter defaults (`app/configs/model_capabilities.yaml`) + `gTTS`. All Colab services bind strictly to `127.0.0.1` (zero tunnels).

```bash
SKIP_BUILD=1 ./run.sh hub status
SKIP_BUILD=1 ./run.sh hub export --task comfy_still --prompt "Moody lighthouse, 9:16" --job-id demo1
SKIP_BUILD=1 ./run.sh hub stop && SKIP_BUILD=1 ./run.sh hub resume && SKIP_BUILD=1 ./run.sh hub clean --yes
RCLONE_REMOTE=gdrive:ai-compute-hub LOCAL_HUB_DIR=./compute_hub bash scripts/rclone_hub_daemon.sh
```

### 8. Tests, Verification Gate & Diagrams

```bash
# Full three-layer gate (Ruff, MyPy, client tsc, 8 fitness sensors, pytest, CLI smoke)
bash harness/verify.sh

# Regenerate all 10 architecture SVGs
venv/bin/python scripts/sync_diagrams.py   # or ./run.sh diagrams sync

# Validate Docker Compose config
docker compose config --quiet
```

### Services & Ports Summary

| Service / Process | Container / Command | Default Port | Purpose |
|---|---|---|---|
| `control_api` | `python -m control_api.main` | `8080` | FastAPI `/v1/*` + built PWA `/app/` (Tailscale-private) |
| `client` (dev only) | `cd client && npm run dev` | `5173` | Vite HMR dev server proxying `/v1` → `127.0.0.1:8080` |
| `redis` | `redis:7-alpine` | `6379` (internal) | Celery broker & backend for Shorts Farmer |
| `worker` | `celery -A services.queue.tasks worker` | — | Executes queued Shorts in isolated per-channel subprocesses |
| `scheduler` | `python app/scheduler/main.py` | — | Persistent 15s APScheduler loop + heartbeat writer |
| `clawupload` | `./run.sh <cmd>` (one-shot) | — | Docker CLI wrapper for manual runs & maintenance |
| `xtts-service` (opt) | `--with-tts` profile / `start_xtts_api.py` | `8020` | GPU XTTS v2 voice synthesis |
| ComfyUI (opt) | external GPU host | `8188` | Local image backend for cinema `full` continuity mode |

---

## Documentation & Config Reference

| File | Purpose |
|---|---|
| [`docs/OPERATIONS_MANUAL.md`](docs/OPERATIONS_MANUAL.md) | Full operator command bible, precedence rules, recipes |
| [`docs/multi_channel_operations_guide.md`](docs/multi_channel_operations_guide.md) | Multi-channel OAuth, folder layout, topic queues |
| [`ClawUpload_System_Design.md`](ClawUpload_System_Design.md) | System design, layering, config hierarchy, Tailnet topology |
| [`harness/state/CONTROL_PLANE_UI.md`](harness/state/CONTROL_PLANE_UI.md) | PWA IA and screen contracts |
| [`FIRST_TEST.md`](FIRST_TEST.md) | Quick smoke test checklist |
| `app/configs/playlists.yaml` | Shorts channel → playlist map and Long niche → playlist map (editable in PWA **Config**) |
| `app/configs/pipelines.yaml` | Resolution, fps, codecs, scene caps, catalog reuse policy |
| `app/configs/model_capabilities.yaml` | Default OpenRouter model matrix for VCE |
| `output/channels/<CHANNEL>/` | Single per-channel credential folder (`client_secrets.json`, `youtube_token.json`, `openrouter.key`, `env.json`) |
| `output/studio_state.json` | Global + per-channel runtime settings and Shorts Farmer schedules |

---

## Troubleshooting Summary

| Symptom | Fix |
|---|---|
| `401 CONTROL_API_BEARER_TOKEN is required` | Server has no token set. Ensure `CONTROL_API_BEARER_TOKEN=...` is in `.env` and restart `control_api` (local `python -m control_api.main` auto-loads `.env` on startup; Docker Compose uses `env_file`). |
| `401 invalid or missing bearer token` | Token entered in **Connection** / Sign-In doesn't match the server (enter the unquoted value if `.env` quotes it). |
| `409 A pipeline run is already active` | Wait for the current run on that same channel to finish; other channels can run in parallel. |
| Farmer says `Global off` or `Worker offline` | Start `redis`, `worker`, and `scheduler`, save the channel schedule, and enable both the channel toggle and global master switch. |
| `Insufficient permission` on upload | Re-authorize YouTube OAuth with `youtube` scope (via **More → Secrets** or `youtube_oauth_setup.py`). |
| XTTS offline / using gTTS | Start `scripts/start_xtts_api.py` on your laptop over Tailscale and verify `voice.xtts_service_url`. |
| Topics empty | Add lines in **Topics** (or `topics/shorts_<CHANNEL>.txt`). |
| Wrong playlist name | Remember Shorts matches `playlists.yaml` by **channel**, Long matches by **niche** — edit under **Config → Playlist profiles**. |
