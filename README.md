# ClawUpload — Automated YouTube & Cinema Studio

ClawUpload is a Python + React studio that produces **Shorts (9:16)**, **Long-Form (16:9)**, and **Cinema / Universe Episodes** from one unified control plane (**Typer CLI**, **FastAPI Control API**, and **12-screen Tailscale PWA** in `client/`). It routes every task across **ephemeral RunPod Spot GPUs + Cloudflare R2** (batch lowest cost), **Colab Compute Hub** (zero-tunnel Drive mailbox), and **OpenRouter APIs** (instant failover + `gTTS` floor) under a single **4-preset / 8-task routing model**.

![ClawUpload System Overview](assets/svg_files/system_overview.svg)

---

## Interactive Documentation & Diagrams

| Tool | Purpose |
|---|---|
| **[Live Workflows (In-App PWA)](http://127.0.0.1:8080/app/workflows)** | Channel-scoped live runs, read-only LangGraph `CinemaCrewGraph` / `CinemaReviewLoop` rail & inspector, gate approvals, and authenticated **Diagrams (12 SVGs)** tab (`?tab=diagrams`) |
| **[Architecture Viewer](docs/architecture_viewer.html)** | Offline `file://` viewer for all **12 Archify-rendered SVGs** with zoom controls and links to interactive HTML diagrams (`assets/archify/*.html`) |
| **[Workflow & LangGraph Tracker](docs/workflow_tracker.html)** | Step through `CinemaCrewGraph`, `CinemaReviewLoop`, `Shorts`, and `Long` — replay real `events.jsonl` traces offline or poll live `GET /v1/runs/{id}/trace` |
| **[System Reference](docs/SYSTEM_REFERENCE.md)** | Complete single-home map: prerequisites, all run modes, every package/module, 12 PWA screens, all CLI commands, all REST endpoints, config precedence, and 9 fitness sensors |
| **[LangGraph & Workflow Tracking](docs/LANGGRAPH_AND_WORKFLOW_TRACKING.md)** | Dual-thread `output/cinema_graph.db` contracts, `interrupt()` gates, 7 `events.jsonl` event types |
| **[RunPod Setup & Savings](docs/RUNPOD_SETUP_AND_SAVINGS.md)** | Budget ephemeral batch GPU setup (`RTX 4090` / `RTX 5090` / `L40S` / `H100`), Cloudflare R2 free tier, Dead-Man Switch watchdog |
| **[Compute Hub Guide](docs/COMPUTE_HUB_GUIDE.md)** | Zero-tunnel Google Colab T4 / TPU v5e-1 / Pro L4 / A100 Drive mailbox setup |
| **[Operations Manual](docs/OPERATIONS_MANUAL.md)** | Detailed operator commands and recipes |
| **[Agent Manual (`AGENTS.md`)](AGENTS.md)** | Rules, architectural invariants, and carve-outs governing AI agent edits |

> **Diagram source of truth:** Regenerate SVGs/HTMLs from `assets/archify/candidates/*.json` using Archify. Do **not** run legacy `scripts/sync_diagrams.py` (it overwrites Archify outputs with legacy templates).

---

## The 3 Production Verticals

| Vertical | Engine | Visuals & Camera | Voice | Reuse Index & Checkpoints |
|---|---|---|---|---|
| **Shorts (`9:16`)** | Deterministic (`shorts_pipeline.py`) | Stills + silent clips, burned subs, `zoom_ratio=0.02`, aborts upload if `>180s` | Single-engine (`colab_hub:*` \| `openrouter:*` \| `gtts`) | `PublishReuseService`; channel-scoped `temp/run_state.json` |
| **Long-Form (`16:9`)** | Deterministic + optional upstream `P10` `topic_curator.py` | Hybrid clips + stills, **no** burned subs, `zoom_ratio=0.02` | Same single-engine selector with emotion/pace shaping | `PublishReuseService`; `temp/run_state.json` |
| **Cinema / Movie** | **LangGraph** `CinemaCrewGraph` (6 nodes) + `CinemaReviewLoop` (7 nodes) | `VisualLookBible`, `SoundBible`, DoP shot grammar, `frame_images` I2V chaining, MuseTalk lip-sync, `zoom_ratio=0.0`, `$0` CPU FFmpeg patcher + `dirty_shots` re-render | Same single-engine selector (default Apache 2.0 `colab_hub:qwen3_tts`; OpenRouter TTS fallback `inworld/tts-2-flash`) | `CinemaCanonReuseService` only; `output/cinema_graph.db` (`thread_id=run_id` & `{run_id}:review`) |

> Shorts and Long **never** run lip-sync, last-frame I2V chaining, or LangGraph loops inside rendering.

---

## Unified 4-Tab Settings & 4 Routing Presets

Configure everything under **Settings** (`ConfigScreen.tsx`) with strict precedence: **non-empty `.env` var > channel profile > global `StudioState` > YAML default**.

- **4 Tabs:** `Compute & Routing` · `Voice & Audio` · `Content Defaults` · `Uploads & Safety`
- **4 Routing Presets:** `budget_batch_runpod` · `api_only_openrouter` · `free_colab` · `custom` (8 per-task toggles compile to legacy flags automatically).
- **Secrets Isolation:** Every YouTube channel stores credentials exclusively in `output/channels/<CHANNEL>/` (`client_secrets.json`, `youtube_token.json`, `openrouter.key`, `env.json`, `runpod.json`, `r2.json`) with read-only fallback to `.env`. Secrets are never written into `compute_hub/` or R2 job manifests.

---

## Quick Start

### 1. Prerequisites
- Python `3.11+` (`venv/`), FFmpeg, Node.js `20+` + `npm`/`pnpm` (for `client/`), Redis (optional for Docker scheduler), Docker & Compose (for containerized runs).
- API keys in `.env` (copy from `.env.example`): `OPENROUTER_API_KEY`, `CONTROL_API_BEARER_TOKEN` (required for all `/v1/*` routes except `/v1/health` and `/app/*`).

### 2. Start Control API + Built PWA
```bash
# Build frontend once (served at /app/)
cd client && npm install && npm run build && cd ..

# Local venv server (auto-loads missing keys from .env)
source venv/bin/activate
PYTHONPATH=app python -m control_api.main
# Open http://127.0.0.1:8080/app/ and sign in with CONTROL_API_BEARER_TOKEN

# Or containerized
docker compose up -d redis control_api
```

### 3. Run Pipelines & Inspect Traces (CLI)
```bash
# Readiness & discovery
SKIP_BUILD=1 ./run.sh setup --channel TOPICSDIGEST
SKIP_BUILD=1 ./run.sh channels list

# Shorts (next pending topic) & Long-Form
./run.sh run --pipeline shorts --channel TOPICSDIGEST --from-file
./run.sh run --pipeline long --niche philosophy --channel TOPICSDIGEST

# Cinema episode (one-instruction intake) + cost estimate + post-render critic
./run.sh movie estimate --universe <U> --character <C> --profile <P> --duration-min 11
./run.sh produce --brief "Episode brief..." --universe <U>
./run.sh movie approve --universe <U> --run-id <ID>
./run.sh movie review --universe <U> --run-id <ID>
./run.sh movie approve-repair --universe <U> --run-id <ID>

# Ephemeral RunPod batch queue
./run.sh runpod enqueue --universe <U> --run-id <ID>
./run.sh runpod sync --universe <U> --run-id <ID>

# Secret-free JSONL execution traces
PYTHONPATH=app venv/bin/python -m cli.main runs list
PYTHONPATH=app venv/bin/python -m cli.main runs trace --run-id <run_id>
```

---

## Verification Gate (3 Layers, 9 Fitness Sensors)

Run before committing any code or documentation change:
```bash
bash harness/verify.sh
```
Enforces Ruff, MyPy, `client/` TypeScript + Vite build, PyTest, CLI smoke, and **9 fitness sensors** (`layering`, `token_fitness`, `catalog_fitness`, `client_fitness`, `runpod_safety_fitness`, plus state/governance checks).

---

## Troubleshooting

- **`ModuleNotFoundError: No module named 'control_api'`:** Always run with `PYTHONPATH=app python -m control_api.main`.
- **`PermissionError: 'compute_hub/jobs'` (root-owned Docker volume):** `LocalMailbox` degrades gracefully to read-only (`writable = False`) so `/v1/runpod/status` never crashes. To restore write access on host:
  ```bash
  sudo chown -R "$USER:$USER" compute_hub output/topics_processed_topicsdigest.csv
  ```
- **Control API `401` on Sign-In:** Ensure `CONTROL_API_BEARER_TOKEN` is set in `.env` (or container env) and restart `control_api`.
- **Docker Compose vs local RunPod:** `config/runpod/profiles.yaml` defaults to Spot `RTX 4090` (`~\$0.34/hr`) and `RTX 5090` (`~\$0.69/hr`, requires `cu128+` worker image). Use `auto_value` to select the cheapest available GPU.
- **Full CLI, API, and pre-deploy checklist:** See [docs/SYSTEM_REFERENCE.md](docs/SYSTEM_REFERENCE.md).
