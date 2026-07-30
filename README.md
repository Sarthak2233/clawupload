# ClawUpload — Automated YouTube Content Studio

ClawUpload is a containerized, AI-driven pipeline that creates and uploads YouTube videos. It features a **Dynamic Control Plane** (CLI) for real-time orchestration of Shorts and Long-form content, with XTTS voice cloning and automatic playlist organization.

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
│  RSS Feeds / Niche Prompt ─────► Topic Generator                    │
│  (rss_digest | non_rss)         (niche-based, any channel)          │
│     │                                    │                          │
│     ▼                                    ▼                          │
│  Script Writer ◄──────────────────► Script Writer                   │
│  (channel-complimentary)          (emotion/pace metadata)           │
│     │                                    │                          │
│     ▼                                    ▼                          │
│  Scene Builder ◄──────────────────► Scene Builder                   │
│  (images only)                    (hybrid video+image scenes)       │
│     │                                    │                          │
│     ├─────────────────┐   ┌──────────────┤                          │
│     ▼                 │   │              ▼                          │
│  Image Gen         XTTS Voice Gen    Image/Video Gen                │
│     │                 │   │              │                          │
│     │                 ▼   ▼              │                          │
│     │        Audio Shaper ◄──────────────┤                          │
│     │        (pauses, pitch, mix)        │                          │
│     │                 │                  │                          │
│     ▼                 ▼                  ▼                          │
│  Video Assembler ◄──────────────► Long Composer                     │
│     │                                    │                          │
│     ▼                                    ▼                          │
│  Multi-Channel YouTube Upload + Playlist Manager ◄────┘             │
│  (Strict _<CHANNEL> OAuth / BYOK Omni Settings)                     │
│                                                                     │
└─────────────────────────────────────────────────────────────────────┘
```

## Pipeline Modes

| Mode | Trigger | Inputs / Topics | Visuals | Voice | Target Channel & Organization |
|------|---------|-----------------|---------|-------|-------------------------------|
| **Shorts (RSS Digest)** | `./run.sh run --pipeline shorts` (mode `1`) | RSS feeds (domain-filtered news/articles) | OpenRouter images | XTTS or gTTS | Selected channel (`-<CHANNEL>`), auto-playlist by domain |
| **Shorts (Non-RSS Prompt)** | `./run.sh run --pipeline shorts --content-type non_rss` (mode `2`) | Prompt/Topic (`--topic` or interactive prompt: kids stories, tutorials) | OpenRouter images | XTTS or gTTS | Selected channel (`-<CHANNEL>`), channel-complimentary AI script persona |
| **Long-form** | `./run.sh run --pipeline long` (mode `3`) | AI topic_generator (niche-based) or `--topic` | Hybrid: silent clips + images | XTTS with emotion/pace | Selected channel (`-<CHANNEL>`), auto-playlist by niche |

**Key Features:**
- **Multi-Channel Control Plane:** Seamlessly switch and target different YouTube channels (`_<CHANNEL>` suffixed credentials in `.env` or interactive TTY selection) with strict zero-fallback OAuth.
- **BYOK Omni Settings:** Dual credentials discovery supports deploying without `.env` secrets by reading BYOK profiles from `output/operator_secrets.json`.
- **Selective Shorts Modes:** Choose between automated RSS feed digests (`rss_digest`) or custom prompt-driven narration (`non_rss` for kids stories, software shortcuts, and tutorials) with channel-complimentary script writing.
- **Dynamic Control Plane:** Manage studio behavior (pausing, niches, domains, channels) via CLI without restarts.
- **Model-generated Video Clips:** Hybrid visual approach using AI video clips and high-quality images.
- **XTTS Voice Cloning:** Scene-level emotional pacing and voice cloning via reference audio.
- **Autonomous Mode (Shorts Farmer):** Set-and-forget automation for Shorts production using a background scheduler and task queue.
- **Automated Organization:** Automatic YouTube playlist creation and categorization.
- **Content-hash Caching:** Avoids redundant audio synthesis for the same script content.

## Operations

**Full operator guide (all 8 control planes, commands, recipes, troubleshooting):**  
[`docs/OPERATIONS_MANUAL.md`](docs/OPERATIONS_MANUAL.md)

**Multi-Channel OAuth & Selective Shorts Operations Guide:**  
[`docs/multi_channel_operations_guide.md`](docs/multi_channel_operations_guide.md)

### Multi-Channel OAuth Setup (Why Two Options?)
- **Option 1 — Standalone Script (Recommended for Docker / VPS):**  
  Run `PYTHONPATH=app python scripts/youtube_oauth_setup.py -c TECH` locally before running pipelines. It opens your browser for consent, saves `youtube_token_TECH.json`, and outputs the exact `YOUTUBE_ACCESS_TOKEN_JSON_TECH=...` string to paste into `.env` or BYOK Omni Settings without wasting AI/rendering credits.
- **Option 2 — Automatic Pipeline Fallback (Local Convenience):**  
  If running locally without pre-existing credentials, `./run.sh run --pipeline shorts --channel TECH` will automatically pause at the upload step, launch the browser consent flow, and save `youtube_token_TECH.json` so you never lose rendered video work.

Quick smoke test pointer: [`FIRST_TEST.md`](FIRST_TEST.md)

---

## Autonomous Mode (Shorts Farmer)

ClawUpload can run as a fully autonomous "farmer" for YouTube Shorts. This mode uses **APScheduler** and **Celery** to trigger runs based on your `playlists.yaml` schedules.

### ⚠️ IMPORTANT: Before Enabling
- **Shorts Only:** Autonomy is strictly for **Shorts**. Long-form videos remain manual (Directed) to ensure high-quality storytelling.
- **Costs:** Background production will consume API credits and YouTube quotas. Use `studio status` to monitor.
- **Activation:** Autonomy is **DISABLED BY DEFAULT**. Starting Docker containers will not trigger runs until enabled via CLI.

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
| `run` | `./run.sh run [args]` | Trigger manual pipelines (`--music-file`, `--prompt-override`, …). |
| `scheduler` | `./run.sh scheduler <cmd>` | Manage background Shorts automation. |
| `config` | `./run.sh config <cmd>` | Update studio settings in real-time. |
| `diagrams` | `./run.sh diagrams sync` | Synchronize SVG architecture diagrams with code. |
| `list` | `./run.sh list <item>` | View configured playlists, domains, or niches. |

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
```

### 3. Setup Assets
- **Background Music:** Place MP3s in `assets/music/{finance,techy,general,space,health,documentary}`.
- **Voice Reference:** (Optional) Add a reference WAV in `voices/` for XTTS.

### 4. Interactive Control
The **Studio CLI** is the primary way to manage your content.
```bash
# View studio status and settings
./run.sh status

# List configured playlists and niches
./run.sh list playlists

# Manually trigger a Shorts run for a specific domain
./run.sh run --pipeline shorts --domain techy
```

---

## Run Command Matrix (CLI)

### Shorts Pipeline (RSS-driven)
```bash
# Run for a specific domain
./run.sh run --pipeline shorts --domain techy
./run.sh run --pipeline shorts --domain space
./run.sh run --pipeline shorts --domain health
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
./run.sh --with-tts run --pipeline long

# OR: Run a standalone XTTS server (e.g. on Colab or remote GPU)
PYTHONPATH=app python scripts/start_xtts_api.py
```

---

## Configuration Reference

| File | Purpose |
|------|---------|
| `app/configs/playlists.yaml` | Defines playlist names, categories, and routing rules. |
| `app/configs/pipelines.yaml` | Technical settings (resolution, fps, worker counts). |
| `app/configs/prompts.yaml` | AI prompt templates for scripts and topics. |
| `app/configs/styles.yaml` | Visual branding (fonts, colors, positions) per profile. |
| `output/studio_state.json` | Dynamic runtime settings (managed via CLI). |

---

## Troubleshooting Summary

| Symptom | Fix |
|---------|-----|
| `Insufficient permission` | Ensure scopes include `youtube` in OAuth JSON. |
| Image placeholders only | Check OpenRouter billing and credits. |
| XTTS not working | Start service with `./run.sh --with-tts`. |
| Playlist not created | Verify `youtube` scope is present in OAuth credentials. |

See [docs/OPERATIONS_MANUAL.md](docs/OPERATIONS_MANUAL.md) for the full detailed runbook.
