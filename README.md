# ClawUpload — Automated YouTube Content Studio

ClawUpload is a containerized, AI-driven pipeline that creates and uploads YouTube videos. It features a **Dynamic Control Plane** (CLI) for real-time orchestration of **Shorts**, **Long-form**, and an experimental **Movie / Universe** cinema track, with XTTS voice cloning, **studio catalog** asset reuse, and automatic playlist organization.

**Roadmap:** [`harness/state/phases.json`](harness/state/phases.json) (phone remote P1+ vs cinema M0–M7). Product vision: [`docs/PRODUCT_LENS.md`](docs/PRODUCT_LENS.md). **Vertical map:** [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md). Cinema MVP: [`docs/movie_engine.md`](docs/movie_engine.md).

## Architecture

![ClawUpload System Overview](assets/svg_files/system_overview.svg)

```
┌─────────────────────────────────────────────────────────────────────┐
│                        ClawUpload Studio                            │
├─────────────────────────────────────────────────────────────────────┤
│                                                                     │
│  [Shorts]                           [Long-form]                     │
│     │                                    │                          │
│     ▼                                    ▼                          │
│  Topics file / --topic ─────────► Topic Generator                   │
│  (topics/shorts_<CHANNEL>.txt)  (niche-based, any channel)          │
│     │                                    │                          │
│     ▼                                    ▼                          │
│  Script Writer ◄──────────────────► Script Writer                   │
│  (script_short_idea)              (emotion/pace metadata)           │
│     │                                    │                          │
│     ▼                                    ▼                          │
│  Scene Builder ◄──────────────────► Scene Builder                   │
│  (hybrid 9:16 scenes)             (hybrid 16:9 scenes)              │
│     │                                    │                          │
│     ├─────────────────┐   ┌──────────────┤                          │
│     ▼                 │   │              ▼                          │
│  Image/Video Gen   XTTS Voice Gen    Image/Video Gen                │
│     │                 │   │              │                          │
│     │                 ▼   ▼              │                          │
│     │        Audio Shaper ◄──────────────┤                          │
│     │        (pauses, pitch, mix)        │                          │
│     │                 │                  │                          │
│     ▼                 ▼                  ▼                          │
│  Shared composer.create_video ◄──────────┘                          │
│  (Shorts: 9:16 + burn_subs | Long: 16:9, no burn)                   │
│     │                                                               │
│     ▼                                                               │
│  Multi-Channel YouTube Upload + Playlist Manager                    │
│  (Strict _<CHANNEL> OAuth / BYOK Omni Settings)                     │
│                                                                     │
│  [Movie / Universe] ──► universes/ YAML + studio_catalog (cinema)   │
│       └── MVP planning + placeholder render (see docs/movie_engine)   │
│                                                                     │
└─────────────────────────────────────────────────────────────────────┘
```

## Pipeline Modes

| Mode | Trigger | Inputs / Topics | Visuals | Voice | Target Channel & Organization |
|------|---------|-----------------|---------|-------|-------------------------------|
| **Shorts (topic file / `--topic`)** | `./run.sh run --pipeline shorts --channel TECH --from-file` | `topics/shorts_<CHANNEL>.txt` via topic_store, or `--topic` override | Hybrid stills + silent clips (9:16) | XTTS or gTTS | Selected channel (`_<CHANNEL>`), auto-playlist by channel |
| **Long-form** | `./run.sh run --pipeline long` | AI topic_generator (niche-based) or `--topic` | Hybrid: silent clips + images (16:9) | XTTS with emotion/pace | Selected channel (`_<CHANNEL>`), auto-playlist by niche |
| **Movie (MVP)** | `./run.sh run --pipeline movie` | `universes/` + premise flags | Placeholder stills → shared composer | Shared voice path | **No movie upload yet** — artifacts under `output/movies/` |

**Key Features:**
- **Multi-Channel Control Plane:** Seamlessly switch and target different YouTube channels (`_<CHANNEL>` suffixed credentials in `.env` or interactive TTY selection) with strict zero-fallback OAuth.
- **BYOK Omni Settings:** Dual credentials discovery supports deploying without `.env` secrets by reading BYOK profiles from `output/operator_secrets.json`.
- **Topic-File Shorts:** Unified `shorts_idea` pipeline driven by `topics/shorts_<CHANNEL>.txt` (`--from-file`) or a one-shot `--topic`; progress in `output/topics_processed_<channel>.csv`.
- **Shared Composer:** Both pipelines use `composer.create_video` (Shorts burn subtitles at 9:16; Long 16:9 without burn).
- **Dynamic Control Plane:** Manage studio behavior (pausing, niches, channels) via CLI without restarts.
- **Model-generated Video Clips:** Hybrid visual approach using AI video clips and high-quality images on both pipelines.
- **XTTS Voice Cloning:** Scene-level emotional pacing and voice cloning via reference audio.
- **Autonomous Mode (Shorts Farmer):** Set-and-forget automation for Shorts production using a background scheduler and task queue (channel-keyed jobs).
- **Automated Organization:** Automatic YouTube playlist creation and categorization.
- **Content-hash Caching:** Avoids redundant audio synthesis for the same script content.
- **Studio catalog:** `output/clawupload_studio.db` indexes publish + cinema generations for reuse ([`docs/studio_catalog_schema.md`](docs/studio_catalog_schema.md)).

## Operations

**Full operator guide (all 8 control planes, commands, recipes, troubleshooting):**  
[`docs/OPERATIONS_MANUAL.md`](docs/OPERATIONS_MANUAL.md)

**Multi-Channel & Topic-File Shorts Operations Guide:**  
[`docs/multi_channel_operations_guide.md`](docs/multi_channel_operations_guide.md)

### Multi-Channel OAuth Setup (Why Two Options?)
- **Option 1 — Standalone Script (Recommended for Docker / VPS):**  
  Run `PYTHONPATH=app python scripts/youtube_oauth_setup.py -c TECH` locally before running pipelines. It opens your browser for consent, saves `youtube_token_TECH.json`, and outputs the exact `YOUTUBE_ACCESS_TOKEN_JSON_TECH=...` string to paste into `.env` or BYOK Omni Settings without wasting AI/rendering credits.
- **Option 2 — Automatic Pipeline Fallback (Local Convenience):**  
  If running locally without pre-existing credentials, `./run.sh run --pipeline shorts --channel TECH --from-file` will automatically pause at the upload step, launch the browser consent flow, and save `youtube_token_TECH.json` so you never lose rendered video work.

Quick smoke test pointer: [`FIRST_TEST.md`](FIRST_TEST.md)

---

## Autonomous Mode (Shorts Farmer)

ClawUpload can run as a fully autonomous "farmer" for YouTube Shorts. This mode uses **APScheduler** and **Celery** to trigger runs based on your `playlists.yaml` schedules.

### ⚠️ IMPORTANT: Before Enabling
- **Shorts Only:** Autonomy is strictly for **Shorts**. Long-form videos remain manual (Directed) to ensure high-quality storytelling.
- **Costs:** Background production will consume API credits and YouTube quotas. Use `studio status` to monitor.
- **Activation:** Autonomy is **DISABLED BY DEFAULT**. Starting Docker containers will not trigger runs until enabled via CLI.
- **Topics:** Keep `topics/shorts_<CHANNEL>.txt` stocked; farmer jobs pull the next unprocessed line per channel.

### 1. Start the Automation Stack
```bash
# Start Redis, Worker, and Scheduler
docker compose up -d
```

### 2. Enable & Monitor
```bash
# Enable the farmer
./run.sh scheduler enable

# Check the queue
./run.sh scheduler status
```

---

## Studio CLI (Dynamic Control Plane)

Day-to-day entry point: `./run.sh <command>` (builds + runs the CLI in Docker).

Full command bible, precedence rules, and recipes: **[`docs/OPERATIONS_MANUAL.md`](docs/OPERATIONS_MANUAL.md)**.

| Command | Usage | Description |
| :--- | :--- | :--- |
| `setup` | `./run.sh setup` | Interactive key/OAuth/asset validation. |
| `status` | `./run.sh status` | Full dashboard: settings, health, and activity. |
| `run` | `./run.sh run [args]` | Trigger manual pipelines (`--channel`, `--from-file`, `--topic`, …). |
| `scheduler` | `./run.sh scheduler <cmd>` | Manage background Shorts automation. |
| `config` | `./run.sh config <cmd>` | Update studio settings in real-time. |
| `diagrams` | `./run.sh diagrams sync` | Synchronize SVG architecture diagrams with code. |
| `list` | `./run.sh list <item>` | View configured playlists, channels, or niches. |

---

## 🎨 Visual Architecture & Interactive Viewer

ClawUpload features a suite of 8 self-contained SVG visual diagrams in `assets/svg_files/` that automatically synchronize with codebase configurations via `./run.sh diagrams sync`.

Explore the interactive dark-mode dashboard:
- **Interactive Studio Dashboard:** [`docs/architecture_viewer.html`](docs/architecture_viewer.html)
- **AI Storytelling Matrix:** [`assets/svg_files/ai_storytelling_matrix.svg`](assets/svg_files/ai_storytelling_matrix.svg)
- **Pipeline Execution Lifecycle:** [`assets/svg_files/pipeline_execution_lifecycle.svg`](assets/svg_files/pipeline_execution_lifecycle.svg)
- **Control Plane & State Hierarchy:** [`assets/svg_files/control_plane_and_state.svg`](assets/svg_files/control_plane_and_state.svg)
- **Distributed GPU Infrastructure:** [`assets/svg_files/distributed_gpu_topology.svg`](assets/svg_files/distributed_gpu_topology.svg)

---

## Directed Content (Long-form Overrides)

For high-quality documentaries, use the **Directed Mode** to steer the AI's creativity:

```bash
# Manual run with a specific story hook
./run.sh run --pipeline long --niche simulation --prompt-override "Tell the story of the 1930s simulation experiment, keep it dark and moody."
```

### 2. Configure Environment
```bash
cp .env.example .env
# Edit .env with your keys
# YOUTUBE_ACCESS_TOKEN_JSON={"token":"...","refresh_token":"...", ...}
# YOUTUBE_ACCESS_TOKEN_JSON_TECH=...   # multi-channel
# CLAWUPLOAD_ACTIVE_CHANNEL=TECH       # optional default
```

### 3. Setup Assets
- **Background Music:** Place MP3s in `assets/music/{techy,general,documentary,…}`.
- **Topic queues:** Add one idea per line under `topics/shorts_TECH.txt` (and KIDS / GENERAL).
- **Voice Reference:** (Optional) Add a reference WAV in `voices/` for XTTS.

### 4. Interactive Control
The **Studio CLI** is the primary way to manage your content.
```bash
# View studio status and settings
./run.sh status

# List configured playlists and channels
./run.sh list playlists
./run.sh list channels

# Manually trigger a Shorts run from the topics file
./run.sh run --pipeline shorts --channel TECH --from-file
```

---

## Run Command Matrix (CLI)

### Shorts Pipeline (topic-file / `--topic`)
```bash
# Next topic from topics/shorts_TECH.txt
./run.sh run --pipeline shorts --channel TECH --from-file

# One-shot topic override
./run.sh run --pipeline shorts --channel TECH --topic "Three Vim Shortcuts"
./run.sh run --pipeline shorts --channel KIDS --topic "The Little Star That Could Not Sleep"

# Hybrid scene counts
./run.sh run --pipeline shorts --channel GENERAL --from-file --num-images 4 --num-videos 2
```

### Long-Form Pipeline (Topic Generator)
```bash
# Run for a specific niche
./run.sh run --pipeline long --niche philosophy
./run.sh run --pipeline long --niche simulation

# Explicit topic override
./run.sh run --pipeline long --topic "Why the universe might be a simulation"
```

### Deployment with XTTS
```bash
# Start with XTTS service (GPU required)
./run.sh --with-tts run --pipeline shorts --channel TECH --from-file

# OR: Run a standalone XTTS server (e.g. on Colab or remote GPU)
PYTHONPATH=app python scripts/start_xtts_api.py
```

---

## Configuration Reference

| File | Purpose |
|------|---------|
| `app/configs/playlists.yaml` | Defines playlist names, categories, channels, niches, and `topics_file` paths. |
| `app/configs/pipelines.yaml` | Technical settings (`shorts_idea`, resolution, fps, worker counts). |
| `app/configs/prompts.yaml` | AI prompt templates for scripts and topics. |
| `app/configs/styles.yaml` | Visual branding (fonts, colors, positions) per profile. |
| `topics/shorts_<CHANNEL>.txt` | Shorts topic queues (one idea per line). |
| `output/studio_state.json` | Dynamic runtime settings (managed via CLI). |

---

## Troubleshooting Summary

| Symptom | Fix |
|---------|-----|
| `Insufficient permission` | Ensure scopes include `youtube` in OAuth JSON. |
| Image placeholders only | Check OpenRouter billing and credits. |
| XTTS not working | Start service with `./run.sh --with-tts`. |
| Playlist not created | Verify `youtube` scope is present in OAuth credentials. |
| No topics left | Add lines to `topics/shorts_<CHANNEL>.txt`. |

See [docs/OPERATIONS_MANUAL.md](docs/OPERATIONS_MANUAL.md) for the full detailed runbook.
