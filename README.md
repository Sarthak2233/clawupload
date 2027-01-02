# ClawUpload — Automated YouTube & Cinema Studio

ClawUpload is a self-hosted studio that helps you plan, write, voice, render, review, and publish **three kinds of videos** from one place — **YouTube Shorts (9:16)**, **Long-Form videos (16:9)**, and **Cinema / Universe episodes** — with strict per-channel isolation, built-in budget caps, and **30 interactive Archify diagrams, 30 guided Story walkthroughs, and 9 Domain Explainers** covering every subsystem, storage engine, module, and service.

You can drive it three ways:
1. **Web / Phone App (PWA)** at `http://127.0.0.1:8080/app/` (with a scroll-driven landing page at `/`)
2. **REST API** (`app/control_api/main.py`) on port `8080`
3. **Command Line (CLI)** via `./run.sh <command>` or `PYTHONPATH=app venv/bin/python -m cli.main <command>`

![ClawUpload System Overview](assets/svg_files/system_overview.svg)

---

## Table of Contents

1. [What ClawUpload Actually Does (Plain English)](#1-what-clawupload-actually-does-plain-english)
2. [All 30 Interactive Archify Diagrams, 30 Stories & 9 Explainers](#2-all-30-interactive-archify-diagrams-30-stories--9-explainers)
3. [The 3 Video Pipelines](#3-the-3-video-pipelines)
4. [Strict Channel-Scoped Workspaces & Secrets](#4-strict-channel-scoped-workspaces--secrets)
5. [Every AI Model We Use (And What It Does)](#5-every-ai-model-we-use-and-what-it-does)
6. [Cinema Deep Dive: Story Format, Sequel Memory & Release Gate](#6-cinema-deep-dive-story-format-sequel-memory--release-gate)
7. [Casting Room (`M10`) & Plot Mandates](#7-casting-room-m10--plot-mandates)
8. [Director Critic & `$0` Surgical Re-Edit Loop](#8-director-critic--0-surgical-re-edit-loop)
9. [Autonomous Shorts Farmer (`APScheduler` + `Redis` + `Celery`)](#9-autonomous-shorts-farmer-apscheduler--redis--celery)
10. [How the Frontend Works (Landing Page + 12-Screen PWA)](#10-how-the-frontend-works-landing-page--12-screen-pwa)
11. [How the Backend Works (Layers, Request Flow & Tracing)](#11-how-the-backend-works-layers-request-flow--tracing)
12. [Complete Storage & Database Architecture (All 14 Tables + Files)](#12-complete-storage--database-architecture-all-14-tables--files)
13. [Compute Routing, Voice Engine & Keeping Costs Low](#13-compute-routing-voice-engine--keeping-costs-low)
14. [Quick Start (Local, Docker, or Fresh Clone)](#14-quick-start-local-docker-or-fresh-clone)
15. [Everyday CLI Commands](#15-everyday-cli-commands)
16. [Verification & Safety Checks](#16-verification--safety-checks)
17. [Troubleshooting](#17-troubleshooting)

---

## 1. What ClawUpload Actually Does (Plain English)

Think of ClawUpload like a small, organized TV studio running on your own computer:

- **Each YouTube channel is its own separate workspace.** Switching channels in the top bar swaps out everything — API keys, YouTube login, playlists, topic queues, movie universes, recent runs, workflow graphs, and RunPod history.
- **Shorts & Long-Form** are fast, predictable pipelines: pick a topic → write a script → make images/clips → generate voiceover → stitch with FFmpeg → upload to YouTube.
- **Cinema** is for recurring stories with a consistent cast and visual style. You can draft an episode for **$0 GPU**, read and edit the script/scenes right in the app, and only start spending GPU/API credits when you click **Release Episode**.
- **You choose where heavy work runs.** By default, writing/critic work goes to cheap OpenRouter APIs, and heavy media jobs can run in cheap **RunPod Spot GPU batches**, on a free **Google Colab** notebook, or directly via API failover.
- **No silent bills.** Every Cinema run has a cost check before rendering, RunPod pods auto-terminate when idle or over cap, and no secrets are ever written into cloud job queues or logs.

---

## 2. All 30 Interactive Archify Diagrams, 30 Stories & 9 Explainers

Open **[`docs/architecture_viewer.html`](docs/architecture_viewer.html)** directly from disk (`file://` — zero server needed) to browse the **live interactive Atlas**:
- **Click any node** for its **Semantic Passport** (plain-English purpose, exact technical invariants, and pinned `HEAD` code lines).
- **Click drilldown badges** (or Header **Back**) to jump between overview, pipeline, module, and database diagrams offline.
- **Play guided Stories** inside every diagram (narrated chapters, camera focus, edge traces, code excerpts, plus on-demand WebM/MP4 export).
- **Read the 9 Domain Explainers** — scrollable interactive pages with sticky diagrams, clickable `@steps`, `@code` excerpts, comparison tables, and verification checklists.

### 9 Domain Explainer Pages
| Domain Explainer | Interactive Diagrams Included |
|---|---|
| **[Platform Overview](assets/archify/explainer_overview.html)** | `system_overview` · `control_plane_and_state` · `backend_request_sequence` |
| **[3 Video Pipelines](assets/archify/explainer_pipelines.html)** | `shorts_pipeline_flow` · `longform_pipeline_flow` · `movie_pipeline_flow` · `pipeline_execution_lifecycle` |
| **[Agentic Cinema & Casting](assets/archify/explainer_cinema_agentic.html)** | `langgraph_workflow_tracker` · `casting_room_and_plot_mandates` · `director_critic_and_reedit_loop` · `sequel_memory_and_release_gate` |
| **[Cinema, Harness & Universe Modules](assets/archify/explainer_cinema_and_harness_modules.html)** | `cinema_services_internals` · `production_harness_and_qc_modules` · `universe_and_canon_subsystem` |
| **[Content, Media, YouTube & Compute Modules](assets/archify/explainer_content_and_media_services.html)** | `content_media_video_audio_services` · `youtube_and_control_plane_services` · `runpod_and_compute_hub_modules` |
| **[Compute, Models & Voice](assets/archify/explainer_compute_and_models.html)** | `distributed_gpu_topology` · `runpod_batch_lifecycle` · `ai_storytelling_matrix` · `unified_voice_and_pricing_routing` |
| **[Channels & Shorts Farmer](assets/archify/explainer_channels_and_farmer.html)** | `channel_isolation_and_secrets` · `scheduler_and_farmer_architecture` |
| **[Databases, Storage Engines & Catalog](assets/archify/explainer_storage_and_ui.html)** | `storage_and_database_schema` · `storage_engines_and_persistence` · `studio_catalog_modules` · `studio_catalog_and_media` |
| **[Files, Repo Tree & Frontend](assets/archify/explainer_files_and_frontend.html)** | `assets_and_media_routing` · `codebase_module_dependency_tree` · `frontend_pwa_and_landing_architecture` |

### All 30 Individual Diagrams (Interactive + Story + Static SVG)

#### System & Infrastructure (7)
| Diagram | What It Shows |
|---|---|
| **[System Overview](assets/svg_files/system_overview.svg)** · [Interactive](assets/archify/system_overview.html) | Root hub linking every pipeline, storage engine, and GPU lane |
| **[Control Plane & State](assets/svg_files/control_plane_and_state.svg)** · [Interactive](assets/archify/control_plane_and_state.html) | Login auth, settings priority order, per-channel folders, and the 15s background scheduler |
| **[Autonomous Shorts Farmer](assets/svg_files/scheduler_and_farmer_architecture.svg)** · [Interactive](assets/archify/scheduler_and_farmer_architecture.html) | `APScheduler` 15s loop, schedule policy, heartbeat file, Redis, Celery worker, and YouTube upload |
| **[Channel Isolation & Secrets](assets/svg_files/channel_isolation_and_secrets.svg)** · [Interactive](assets/archify/channel_isolation_and_secrets.html) | How every screen, queue, playlist, universe, and API route stays locked to one channel |
| **[Frontend & Landing Page](assets/svg_files/frontend_pwa_and_landing_architecture.svg)** · [Interactive](assets/archify/frontend_pwa_and_landing_architecture.html) | How the landing page (`/`), 12-screen React app (`/app/*`), tokens, and API client connect |
| **[Distributed GPU Topology](assets/svg_files/distributed_gpu_topology.svg)** · [Interactive](assets/archify/distributed_gpu_topology.html) | Where each task runs across RunPod Spot, Colab Drive Hub, OpenRouter, and local FFmpeg |
| **[Studio Catalog & Media](assets/svg_files/studio_catalog_and_media.svg)** · [Interactive](assets/archify/studio_catalog_and_media.html) | How reusable images/clips are indexed separately for Shorts/Long vs Cinema |

#### Module, Service & Storage Internals (9 — New)
| Diagram | What It Shows |
|---|---|
| **[All Storage Engines & Caches](assets/svg_files/storage_engines_and_persistence.svg)** · [Interactive](assets/archify/storage_engines_and_persistence.html) | Both SQLite DBs, `studio_state.json`, `events.jsonl`, `0600` folders, `voice_cache`, `PipelineCheckpoint`, `script_store`, `run_registry`, R2, and `LocalMailbox` |
| **[Studio Catalog Modules (29)](assets/svg_files/studio_catalog_modules.svg)** · [Interactive](assets/archify/studio_catalog_modules.html) | `api.py` facade, `ports.py`, `domain/models.py`, application reuse services, `fake_catalog.py`, and all 9 SQLite repositories |
| **[Cinema Services (22)](assets/svg_files/cinema_services_internals.svg)** · [Interactive](assets/archify/cinema_services_internals.html) | Every module inside `app/services/cinema/` grouped by story, continuity, audio/visual, assembly/patching, and cost gates |
| **[Production Harness & QC (16)](assets/svg_files/production_harness_and_qc_modules.svg)** · [Interactive](assets/archify/production_harness_and_qc_modules.html) | Every module in `app/services/production_harness/` including `crew_graph`, `review_loop`, infra clients, and `qc/*` |
| **[Universe & Canon Subsystem (8)](assets/svg_files/universe_and_canon_subsystem.svg)** · [Interactive](assets/archify/universe_and_canon_subsystem.html) | `schema`, `registry`, `series`, `memory`, `portrait`, `location_plate`, `voice_seed`, `voice_fallback_resolver` + `story_mode` & `memory.json` |
| **[Content, Media, Video & Audio (20)](assets/svg_files/content_media_video_audio_services.svg)** · [Interactive](assets/archify/content_media_video_audio_services.html) | Every deterministic generator, cache, subtitle, geometry, effects, and composer module |
| **[YouTube, Control Plane & Utils (25)](assets/svg_files/youtube_and_control_plane_services.svg)** · [Interactive](assets/archify/youtube_and_control_plane_services.html) | OAuth/uploaders, `effective_config`, `graph_inspector`, `channel_credentials`, `run_trace`, and `app/utils/*` |
| **[RunPod, Hub & Media Spine (16)](assets/svg_files/runpod_and_compute_hub_modules.svg)** · [Interactive](assets/archify/runpod_and_compute_hub_modules.html) | REST v2 client, `r2_mailbox`, Dead-Man Switch watchdog, Colab Drive Hub, and `studio_media` spine |
| **[Complete Module Tree](assets/svg_files/codebase_module_dependency_tree.svg)** · [Interactive](assets/archify/codebase_module_dependency_tree.html) | Full hierarchy across `app/` (all 16 `services/*`), `client/src/`, `config/`, `docker/`, `notebooks/`, `harness/`, and `.agents/` |

#### Pipelines, Agents & Requests (8)
| Diagram | What It Shows |
|---|---|
| **[LangGraph Dual-Thread Map](assets/svg_files/langgraph_workflow_tracker.svg)** · [Interactive](assets/archify/langgraph_workflow_tracker.html) | The 6-node planning crew + 7-node post-render review loop and pause/approve gates |
| **[Sequel Memory & Release Gate](assets/svg_files/sequel_memory_and_release_gate.svg)** · [Interactive](assets/archify/sequel_memory_and_release_gate.html) | Standalone / Limited Series / Episodic formats, `episode_log.yaml`, Edit → Release (`409` lock) |
| **[Casting Room & Mandates (M10)](assets/svg_files/casting_room_and_plot_mandates.svg)** · [Interactive](assets/archify/casting_room_and_plot_mandates.html) | Read-only chat proposals, creator lock, pinned protection, soft-retire, and `casting_ledger.yaml` |
| **[Director Critic & Re-Edit Loop](assets/svg_files/director_critic_and_reedit_loop.svg)** · [Interactive](assets/archify/director_critic_and_reedit_loop.html) | Frame sampling, Vision Critic `edit_notes`, `$0` FFmpeg patching, cost gate, `dirty_shots` re-render |
| **[Shorts Pipeline (9:16)](assets/svg_files/shorts_pipeline_flow.svg)** · [Interactive](assets/archify/shorts_pipeline_flow.html) | Step-by-step vertical video flow including burned captions and the 180-second safety check |
| **[Long-Form Pipeline (16:9)](assets/svg_files/longform_pipeline_flow.svg)** · [Interactive](assets/archify/longform_pipeline_flow.html) | Educational widescreen video flow with optional AI Topic Curator (`P10`) |
| **[Movie / Cinema Pipeline](assets/svg_files/movie_pipeline_flow.svg)** · [Interactive](assets/archify/movie_pipeline_flow.html) | Look Bible, Casting Room, shot planning, I2V chaining, lip-sync, and surgical re-edits |
| **[Backend Request Sequence](assets/svg_files/backend_request_sequence.svg)** · [Interactive](assets/archify/backend_request_sequence.html) | What happens step by step from clicking a button in the UI to reading live trace events |

#### Storage, Pricing & Lifecycles (6)
| Diagram | What It Shows |
|---|---|
| **[Database Schema (All 14 Tables)](assets/svg_files/storage_and_database_schema.svg)** · [Interactive](assets/archify/storage_and_database_schema.html) | Complete ERD of **every physical table, column, key, and FK** in `clawupload_studio.db` |
| **[Voice & Live Pricing Flow](assets/svg_files/unified_voice_and_pricing_routing.svg)** · [Interactive](assets/archify/unified_voice_and_pricing_routing.html) | 4 routing presets, one voice selector, live OpenRouter price cache, and `gTTS` fallback |
| **[RunPod Batch Lifecycle](assets/svg_files/runpod_batch_lifecycle.svg)** · [Interactive](assets/archify/runpod_batch_lifecycle.html) | Ephemeral pod boot, R2 job polling, Dead-Man Switch watchdog, and self-termination |
| **[Pipeline Execution Lifecycle](assets/svg_files/pipeline_execution_lifecycle.svg)** · [Interactive](assets/archify/pipeline_execution_lifecycle.html) | Checkpoints, spend-gate pauses, retries, failover, and secret-free run logs |
| **[AI Storytelling Dataflow](assets/svg_files/ai_storytelling_matrix.svg)** · [Interactive](assets/archify/ai_storytelling_matrix.html) | How Look Bible, Sound Bible, Scene State Ledger, and Prompt Compiler keep continuity |
| **[Assets & Media Routing Tree](assets/svg_files/assets_and_media_routing.svg)** · [Interactive](assets/archify/assets_and_media_routing.html) | Full folder map: code, configs, `universes/`, `output/`, `voices/`, `music/`, and R2 transit |

> **Auto-Doc-Sync Governance:** All agent rules, skills, plans, and hooks live in the single universal **`.agents/`** folder (`.cursor/` has been removed). Whenever a system module, DB table, storage engine, model, route, or screen changes, agents follow **[`.agents/rules/07-clawupload-documentation.mdc`](.agents/rules/07-clawupload-documentation.mdc)** to sync the matching diagrams, Stories, Explainers, portal hub, and `README.md`. Do **not** run legacy `scripts/sync_diagrams.py`.

---

## 3. The 3 Video Pipelines

| Vertical | Best For | How It Runs | Captions & Motion | Asset Reuse |
|---|---|---|---|---|
| **Shorts (`9:16`)** | Fast vertical clips (≤ 3 min) | Straight-line Python (`shorts_pipeline.py`) | Burned-in captions, subtle `zoom_ratio=0.02`, upload aborted if `>180s` | `PublishReuseService` (`publish_*` tables) |
| **Long-Form (`16:9`)** | Educational / thought-provoking videos | Straight-line Python (`long_video_pipeline.py`) + optional `topic_curator.py` ideas | **No** burned-in captions, hybrid stills + clips, `zoom_ratio=0.02` | `PublishReuseService` (`publish_*` tables) |
| **Cinema / Movie** | Consistent characters, multi-part stories, episodic universes | `ProductionDirector` + optional **LangGraph** `CinemaCrewGraph` (6 nodes) & `CinemaReviewLoop` (7 nodes) | **No** burned-in captions, `zoom_ratio=0.0` (camera moves only when the shot asks), lip-sync & I2V chaining | `CinemaCanonReuseService` (`cinema_*` tables only) |

Shorts and Long **never** run LangGraph loops, lip-sync, or last-frame video chaining — they stay simple, fast, and predictable.

![LangGraph Workflow Tracker](assets/svg_files/langgraph_workflow_tracker.svg)

---

## 4. Strict Channel-Scoped Workspaces & Secrets

![Channel Isolation & Secrets](assets/svg_files/channel_isolation_and_secrets.svg)

When you switch the channel dropdown in the top bar:
- **Zero "All channels" view anywhere:** Workflows, Cinema, Queues, Dashboard stats, Playlists, and RunPod history always show **only** the active channel.
- **No stale flashes:** Switching channels clears old lists immediately and cancels slow in-flight requests using `AbortController`.
- **Server-side protection (`403 Forbidden`):** Direct-ID endpoints verify ownership before returning or modifying anything.
- **Per-channel files:**
  - Secrets: `output/channels/<CH>/` (`client_secrets.json`, `youtube_token.json`, `openrouter.key`, `runpod_r2.json` at mode `0600`, optional `env.json`)
  - Playlist overrides: `output/channels/<CH>/playlists.yaml` (merged automatically at runtime when `CLAWUPLOAD_CHANNEL_SCOPE` is set)
  - Long-form queues: `topics/long_<CH>_<NICHE>.txt` + `output/topics_processed_long_<CH>_<NICHE>.csv`
  - Shorts queues: `topics/shorts_<CH>.txt` + `output/topics_processed_<ch>.csv`
  - Universes: `universes/<id>/universe.yaml` carries `owner_channel: <CH>` (`_example` stays an unassigned template)
- **Claiming older data:** Assign legacy unowned universes, movie runs, or global `topics/long_<NICHE>.txt` queues explicitly:
  ```bash
  ./run.sh channels claim --channel TOPICSDIGEST --universe my_old_universe
  ./run.sh channels claim --channel TOPICSDIGEST --movie-run my_old_universe/run-123
  ./run.sh channels claim --channel TOPICSDIGEST --long-niche philosophy
  ```

---

## 5. Every AI Model We Use (And What It Does)

All defaults below come directly from [`app/configs/model_capabilities.yaml`](app/configs/model_capabilities.yaml), [`config/runpod/profiles.yaml`](config/runpod/profiles.yaml), and [`config/colab_hub/profiles.yaml`](config/colab_hub/profiles.yaml). Every model can be overridden in **Settings** (`ConfigScreen`) or via environment variables.

### A. OpenRouter API Models (Writing, Critic, Fast Media & Fallbacks)

| Job | Default Model | Alternative / Fallback | Approximate Cost | Override Key |
|---|---|---|---|---|
| **Shorts & Long Scripts, Titles** | `nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free` | `google/gemini-3.1-flash-lite` or `deepseek/deepseek-chat` | Free tier / low per-token | `OPENROUTER_SCRIPT_MODEL` / `OPENROUTER_TITLE_MODEL` |
| **Cinema Beat Sheet & Casting Chat** | `google/gemini-3.1-flash-lite` | `deepseek/deepseek-chat` (or Colab Hub LLM first) | Very low per-token | `OPENROUTER_SCRIPT_MODEL` / `cinema.script_model` |
| **Director Vision Critic** | `google/gemini-3.1-flash-lite` | Rule-based local fallback when offline | Low per-token | `CLAWUPLOAD_CRITIC_MODEL` / `cinema.critic_model` |
| **Background Music Mood Picker** | `nvidia/nemotron-3-super-120b-a12b:free` | Keyword mood matcher | Free tier | hardcoded in `music_selector.py` |
| **Images / Scene Stills** | `google/gemini-3.1-flash-lite-image` | Placeholder card if offline | `~$0.0336` / image | `OPENROUTER_IMAGE_MODEL` / `cinema.image_model` |
| **Video Clips (I2V)** | `bytedance/seedance-2.5-flash` | `bytedance/seedance-2.0`, `alibaba/wan-3.0` | `$0.0673/s` (480p) · `$0.143/s` (720p) | `OPENROUTER_VIDEO_MODEL` / `cinema.video_model` |
| **Lip-Sync Failover (`480p`)** | `alibaba/happywan` | Runs when GPU MuseTalk is offline | `$0.05/s` (480p) · `$0.10/s` (720p) | `cinema.lipsync_failover_model` |
| **Lip-Sync Failover (`720p`)** | `google/gemini-omni-1.2-flash` | Runs when GPU MuseTalk is offline | `$0.0695/s` | `cinema.lipsync_failover_model` |
| **Voice / Narration (TTS Fallback)** | `inworld/tts-2-flash` | `inworld/tts-2`, `google/gemini-3.8-flash-lite-tts`, `google/gemini-3.8-flash-tts`, then `gTTS` | `$15/1M chars` (flash) · `$20/1M` (std) · `$0.50 in / $9 out per M` (Gemini) | `OPENROUTER_TTS_MODEL` / `voice.openrouter_tts_model` |

> **Pricing note:** OpenRouter adds a `5.5%` deposit fee (`openrouter_deposit_fee_pct`). The app also fetches live prices from OpenRouter and caches them for 30 minutes (`utils/openrouter_pricing.py`).

### B. RunPod Ephemeral Batch GPU Models (11 Stages — Lowest Cost for Big Batches)

Models are downloaded on demand inside temporary `/tmp/models` when a batch pod boots, and deleted automatically when the pod terminates (`$0` idle storage).

| Stage # | Stage Key | Model (Hugging Face Repo) | What It Does | Approx Size |
|---|---|---|---|---|
| 1 | `comfy_still` | `black-forest-labs/FLUX.1-schnell` | Generates sharp scene stills & character frames | ~12 GB |
| 2 | `comfy_inpaint` | `black-forest-labs/FLUX.1-Fill-dev` | Fixes props, hands, or small regions inside a frame | ~12 GB |
| 3 | `comfy_ipadapter` | `XLabs-AI/flux-ip-adapter` | Locks character face & outfit consistency across shots | ~2 GB |
| 4 | `tts_batch` | `Qwen/Qwen3-TTS-12Hz-1.7B-Base` | Clones consistent character voices (Apache 2.0, commercial OK) | ~4 GB |
| 5 | `tts_voice_design` | `Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign` | Creates a brand-new character voice from a text description | ~4 GB |
| 6 | `comfy_clip` | `Wan-AI/Wan2.2-I2V-A14B-Diffusers` + `lightx2v/Wan2.2-Lightning` LoRA | Turns stills into smooth 5s Image-to-Video clips in 4 steps | ~18 GB |
| 7 | `comfy_controlnet` | `Wan-AI/Wan2.2-Fun-Control` | Pose/camera-guided video clip repairs | ~18 GB |
| 8 | `musetalk_lipsync` | `TMElyralab/MuseTalk` | Syncs character lips accurately to dialogue audio | ~3 GB |
| 9 | `comfy_upscale` | `ai-forever/Real-ESRGAN` | Upscales draft frames/clips to crisp final resolution | ~1 GB |
| 10 | `rife_interpolate` | `hzwer/Practical-RIFE` | Smooths frame rate (e.g., 16 fps → 24/30 fps) | ~1 GB |
| 11 | `whisper_transcribe` | `Systran/faster-whisper-large-v3-turbo` | Transcribes audio for subtitles, timing & QC checks | ~2 GB |

**Supported RunPod Spot GPUs (`config/runpod/profiles.yaml`):**
- **`rtx_4090`** (24 GB VRAM · `~$0.34/hr` Spot) — Cheapest draft GPU (`480p` ~43s / 5s clip)
- **`rtx_5090`** (32 GB VRAM · `~$0.69/hr` Spot, requires `cu128+` worker image) — Best speed-per-dollar balance (`480p` ~32s / 5s clip, `720p` ~116s)
- **`l40s`** (48 GB VRAM · `~$0.79/hr` Spot) — High VRAM option
- **`h100_80gb`** (80 GB VRAM · `~$1.99/hr` Spot) — Fastest (`480p` ~20s / 5s clip, `720p` ~74s)

### C. Google Colab Compute Hub Models (Optional Free / Pro Drive Mailbox)

| Runtime Tier | Plan | Text LLM | Images | Video Clips | Voice (TTS) | Transcribe |
|---|---|---|---|---|---|---|
| **`free_t4`** (15 GB) | Free | `qwen3:8b` (Ollama) | `SDXL-Lightning` or `FLUX.1-schnell Q4` | `LTX-Video 2B` *(off by default — slow on T4)* | `Qwen3-TTS 0.6B` + `1.7B VoiceDesign` | `Whisper small` |
| **`free_tpu_v5e1`** (16 GB HBM) | Free | `Qwen/Qwen3-8B` | *Not supported (no CUDA)* → OpenRouter | *Not supported* → OpenRouter | *Not supported* → OpenRouter / `gTTS` | *Not supported* |
| **`pro_l4`** (24 GB) | Pro | `qwen3:14b` (Ollama) | `FLUX.1-schnell Q4` | `Wan 2.1 14B GGUF` | `Qwen3-TTS 1.7B` + `VoiceDesign` | `Whisper large-v3-turbo` |
| **`pro_a100`** (40–80 GB) | Pro/Ultra | `qwen3:14b` (Ollama) | `FLUX.1-schnell Q4` | `Wan 2.1 14B GGUF` | `Qwen3-TTS 1.7B` + `VoiceDesign` (+ LoRA training) | `Whisper large-v3` |

### D. Voice Engines & Commercial Licenses

| Engine Key | Where It Runs | License | Cloning / Voice Design |
|---|---|---|---|
| `colab_hub:qwen3_tts` *(default)* | RunPod / Colab GPU | **Apache 2.0** (commercial OK) | Yes / Yes (`VoiceDesign`) |
| `colab_hub:kokoro` | Colab / GPU | **Apache 2.0** (commercial OK) | Presets only (<1 GB VRAM) |
| `colab_hub:zonos` | Colab / GPU | **Apache 2.0** (commercial OK) | Yes / No |
| `colab_hub:xtts_v2` | **Colab-only** (local XTTS removed) | CPML (non-commercial only) | Yes / No |
| `openrouter:<slug>` | OpenRouter API | Provider TOS | Uses provider voices |
| `gtts` | Local CPU | Free fallback | Simple narrator floor (always available) |

### E. Local Non-AI Tools (Always `$0`)
- **`FFmpeg` / `ffprobe`:** Stitches video/audio, checks the Shorts 180s limit, extracts start/mid/end frames for the Director Critic, burns Shorts captions, and applies `$0` CPU patches (`scene_XXX_patched.mp4`).

---

## 6. Cinema Deep Dive: Story Format, Sequel Memory & Release Gate

![Sequel Memory & Release Gate](assets/svg_files/sequel_memory_and_release_gate.svg)

### Choose the story format when creating a universe
| Story Format | What It Does |
|---|---|
| **Standalone (`standalone`)** | Locks `planned_episodes = 1`. Script gets a directive to finish the whole story with no cliffhanger. Marks the universe `completed` after Episode 1 finishes rendering. |
| **Limited Series (`limited_series`)** | Tracks `Part X of N` (e.g., 2-part movie or 3-part trilogy). Mid-parts build tension into the next part; Part `N` gets a **Finale** directive to resolve every thread and marks the universe `completed`. |
| **Episodic (`episodic`)** | Open-ended ongoing series. Every new episode reads the **last 3 episode recaps** from `universes/<U>/episode_log.yaml`. |

Need another episode after a standalone or limited series finishes? Click **Extend +1 Episode** in Cinema Studio (or call `POST /v1/cinema/universes/{u}/extend`).

### Prepare → Review & Edit → Release
1. **Prepare Draft ($0 GPU):** Writes the beat sheet, screenplay, shot list, scene state ledger, continuity check, and cost estimate using CPU + LLM, stopping cleanly at Gate A (`release_state: "draft"`).
2. **Edit in the App:** Update the title, premise, scene narration/visual prompts, or screenplay markdown and click **Save Draft Edits** (`PUT /v1/movie/runs/{u}/{id}/script`), which atomically regenerates dependent CPU artifacts.
3. **Release Episode:** Click **Release Episode** (`POST /v1/movie/runs/{u}/{id}/release`). It locks `release_state="releasing"` (duplicate clicks and post-release edits return `409 Conflict`), approves Gate A + `CanonRefs`, resumes `CinemaCrewGraph` if paused, and starts rendering using your edited files from disk.
4. **Automatic Sequel Memory:** Only after a **real** completed render (never `dry_run`, `review_only`, or failed runs), the recap is appended idempotently to `universes/<U>/episode_log.yaml` — and injected **before** `try_hub_llm()` so both Colab Hub and OpenRouter receive it.

---

## 7. Casting Room (`M10`) & Plot Mandates

![Casting Room & Plot Mandates](assets/svg_files/casting_room_and_plot_mandates.svg)

Cinema includes a **two-way Casting Director chat** (`app/services/cinema/casting_director.py`) so characters and plot beats can evolve naturally across episodes:
- **Chat is strictly read-only:** Talking to the Casting Director never silently changes your canon files — it saves the transcript in `universes/<U>/casting_sessions/*.json` and returns structured `CastingProposal` cards.
- **You confirm & lock:** Click **Lock** (`POST /v1/cinema/universes/{u}/casting/lock`) to write character/outfit/location changes or plot mandates into canon and record the event in `casting_ledger.yaml`.
- **Creator protection:** Characters stamped `authority="creator"` or `pinned=true` are never silently killed off or altered by AI.
- **Soft-retire, never delete:** Unused `ai_auto` characters transition to `dormant`, `departed`, `deceased`, or `flashback_only` — YAML files are always kept for flashbacks and history.
- **Policies (`auto_cast_policy`):** `confirm_all` *(default)*, `auto_minor_only`, or `auto_all`.

---

## 8. Director Critic & `$0` Surgical Re-Edit Loop

![Director Critic & Re-Edit Loop](assets/svg_files/director_critic_and_reedit_loop.svg)

After a Cinema episode renders, `CinemaReviewLoop` (`app/services/production_harness/review_loop.py`) checks quality without re-rendering the whole movie:
1. **Frame sampling (`$0` CPU):** `FFmpeg` extracts start, mid, and end JPEG frames for up to 24 shots.
2. **Vision Critic:** Reviews timing, visual glitches, and lip-sync status into `edit_notes_v{pass}.json` (falls back to rule-based checks if offline).
3. **`$0` CPU patching first:** Applies safe trim/grade/audio fixes to `scene_XXX_patched.mp4` — **never overwriting originals**.
4. **Targeted GPU repair gate:** Prices only the broken `dirty_shots` against your budget cap and pauses at the `Repair` interrupt (`auto_reedit_gpu: False` default, `max_review_passes: 2` hard cap). Only after you approve does it enqueue `--dirty-only` jobs to RunPod/ComfyUI.

---

## 9. Autonomous Shorts Farmer (`APScheduler` + `Redis` + `Celery`)

![Autonomous Shorts Farmer](assets/svg_files/scheduler_and_farmer_architecture.svg)

If you want hands-free Shorts publishing on a schedule, run `redis`, `worker`, and `scheduler` alongside `control_api`:
- **`StudioScheduler` (`app/scheduler/scheduler.py`):** Syncs every 15 seconds with `output/studio_state.json`, checks each channel's active time window, keep-alive expiration, daily run cap, and `pause_all_uploads`, and writes `output/scheduler_heartbeat.json`.
- **`Redis` + `Celery` (`app/services/queue/tasks.py`):** Dispatches `run_shorts_pipeline_task` with isolated channel environment variables so parallel channels never mix credentials.
- **Optional:** If you only run Shorts, Long-Form, or Cinema manually, you do **not** need Redis, Celery, or the scheduler.

---

## 10. How the Frontend Works (Landing Page + 12-Screen PWA)

![Frontend & Landing Page Architecture](assets/svg_files/frontend_pwa_and_landing_architecture.svg)

`client/` is a **Vite multi-page build** with self-hosted WOFF2 fonts (`@fontsource/*` — zero external CDN fetches) and Espresso / Parchment / Vermilion brand tokens (`client/src/styles/tokens.css`, enforced by `token_fitness.py`).

- **`/` (`client/landing.html`):** Scroll-driven product landing page with parallax hero, interactive 4-act Cinema rail, preset cost preview, health ping, and **Pause/Play motion** toggle.
- **`/app/*` (React 12-screen Studio PWA):**
  - **Dashboard** (`StatusScreen`) — quick create cards, readiness chips, active model map, recent runs & catalog counts.
  - **Content & Queues** (`TopicsScreen`) — Shorts queue CRUD, channel-scoped Long queue, and AI Topic Curator (`P10`).
  - **Create** (`ProduceScreen`) — launch Shorts or Long with live cost breakdown (`CostBreakdownCard`).
  - **Cinema Studio** (`CinemaScreen`) — Cast & Models (Story Format selector + sequel timeline), Casting Room chat, Launch Episode, and Runs (Script Editor, Release button, Director Review & Surgical Re-Edit).
  - **Workflows & LangGraph** (`WorkflowsScreen`) — live runs strictly for the active channel, interactive node graph rail, checkpoint inspector, and **Diagrams (21)** gallery.
  - **Health & Farmer** (`HealthScreen`) — per-channel scheduler timer, RunPod batch panel, Colab Hub status, temp cleanup.
  - **Settings** (`ConfigScreen`) — 4 tabs (`Compute & Routing`, `Voice & Audio`, `Content Defaults`, `Uploads & Safety`) + per-channel **Playlists**.
  - **Secrets** (`SecretsScreen`) — YouTube OAuth connect, OpenRouter key, RunPod API key, and Cloudflare R2 config (redacted presence flags only).
  - **Setup**, **Guide**, **More**, **Sign In** — guided onboarding and bearer token login.
- **Top bar (`AppShell`):** Live RunPod pill (hides idle `GPU: OFF` below `640px` so mobile never clips `+ Create`, while always keeping an active pod's **STOP** button visible), channel switcher, `⌘K` search, and `?` guide modal.

---

## 11. How the Backend Works (Layers, Request Flow & Tracing)

![Backend Request Sequence](assets/svg_files/backend_request_sequence.svg)

Imports strictly flow downward (enforced by `harness/sensors/architecture_fitness.py`):
`cli / control_api / scheduler` → `pipelines` → `services` → `core / utils`.

- **Process isolation:** `run_worker.py` runs each Shorts/Long job in its own subprocess with `build_channel_process_env()` so one channel's OAuth token can never leak into another.
- **Read-only graph inspection:** `graph_inspector.py` opens `output/cinema_graph.db` with SQLite `mode=ro` URI and a short timeout so polling never locks or creates the database.
- **Secret-free Observability (`output/traces/<pipeline>/<run_id>/events.jsonl`):** Every vertical logs redacted events across **7+ structured types**: `run_start`, `run_end`, `route_decision`, `model_io`, `frame_chain`, `lipsync`, `spend_gate`, and `graph_node` (optional OpenTelemetry mirror via `CLAWUPLOAD_OTEL_ENDPOINT`).

---

## 12. Complete Storage & Database Architecture (All 14 Tables + Files)

![Studio Catalog SQLite Schema — All 14 Tables](assets/svg_files/storage_and_database_schema.svg)

### A. All 14 Tables in `output/clawupload_studio.db`
Verified directly against `app/services/studio_catalog/migrations/001..003.sql`. Every external caller imports strictly through `services.studio_catalog.api`.

| Table | Domain | What It Stores |
|---|---|---|
| `schema_migrations` | Meta | Tracks which SQL migrations (`1..3`) have been applied |
| `media_blobs` | Blobs | Content-addressed archive of images/clips/audio keyed by unique `sha256` |
| `blob_origin` | Blobs | Which vertical (`publish` or `cinema`) and run first archived a blob |
| `vertical_blob_bridge_audit` | Blobs | Legacy cross-vertical audit table (renamed from `cross_vertical_blob_use`; dormant under `cinema_only`) |
| `publish_runs` | Publish | Every Shorts & Long run (channel, niche, topic, aspect ratio, YouTube ID) |
| `publish_generations` | Publish | Scripts, images, and clips indexed for reuse (`idx_publish_generations_hash`) |
| `publish_generation_blobs` | Publish | Links `publish_generations` → `media_blobs` |
| `publish_reuse_events` | Publish | Audit trail whenever a Shorts/Long run reuses an existing asset |
| `cinema_universes` | Cinema | SQLite mirror of `universes/<U>/universe.yaml` |
| `cinema_series` | Cinema | Spinoff / series arcs inside a universe |
| `cinema_runs` | Cinema | Every Cinema episode run (universe, channel, premise, duration budget) |
| `cinema_episodes` | Cinema | Maps a `cinema_run` 1:1 to an `episode_number` inside a `series_id` |
| `cinema_generations` | Cinema | Canon shots & planning JSON (`character_id`, `outfit_preset`, `reused_blob_id`) |
| `cinema_generation_blobs` | Cinema | Links `cinema_generations` → `media_blobs` |

### B. All Companion File Stores (Auto-Created on Fresh Clone)
No database, secret, or runtime file is committed to git. On a fresh clone, everything initializes automatically:

| Location | Format | Purpose |
|---|---|---|
| `output/cinema_graph.db` | SQLite (`SqliteSaver`) | LangGraph checkpoints for `CinemaCrewGraph` (`run_id`) & `CinemaReviewLoop` (`{run_id}:review`) |
| `output/studio_state.json` | JSON (atomic) | Global settings, routing preset, active channel, and per-channel scheduler config |
| `output/control_runs.json` | JSON (atomic) | Live status of Control API-launched jobs |
| `output/runpod_sessions.json` | JSON (atomic) | Active & historical RunPod pod sessions tracked by the watchdog |
| `output/scheduler_heartbeat.json` | JSON | Updated every 15s by `StudioScheduler` to show live health |
| `output/channels/<CH>/` | Folder (`0600` keys) | `client_secrets.json`, `youtube_token.json`, `openrouter.key`, `runpod_r2.json`, `env.json`, `playlists.yaml` |
| `output/channel_credentials.json` | JSON | Legacy metadata index (read fallback) |
| `topics/shorts_<CH>.txt` & `output/topics_processed_<ch>.csv` | TXT / CSV | Per-channel Shorts queue and processed history |
| `topics/long_<CH>_<NICHE>.txt` & `output/topics_processed_long_<CH>_<NICHE>.csv` | TXT / CSV | Per-channel Long-Form queue and processed history |
| `universes/<U>/` | YAML / JSON | `universe.yaml` (`owner_channel`, `story_mode`, `planned_episodes`), `characters/*.yaml`, `locations/*.yaml`, `spinoffs/*.yaml`, `episode_log.yaml`, `casting_ledger.yaml`, `casting_sessions/*.json` |
| `output/movies/<U>/<run_id>/` | JSON / MD / MP4 | `manifest.json`, `production_manifest.json`, `beat_sheet.json`, `screenplay.md`, `shot_list.json`, `scene_state_ledger.json`, `casting_report.json`, `continuity_report.json`, `qc_report.json`, `approvals.json`, `spend_ledger.json`, `edit_notes_v*.json`, `final.mp4` |
| `output/traces/<pipeline>/<run_id>/events.jsonl` | JSONL | Secret-free execution & model I/O logs |
| `assets/music/<mood>/` & `voices/` | Audio | Music beds and voice seed WAVs |
| `/compute_hub/` | Transit folder | Temporary local mirror for R2 / Google Drive jobs (`cleanup_remote=True` post-sync) |

---

## 13. Compute Routing, Voice Engine & Keeping Costs Low

![Unified Voice Engine, Routing Presets & Live Pricing Flow](assets/svg_files/unified_voice_and_pricing_routing.svg)

- **Settings precedence:** Non-empty `.env` var > channel profile > active preset / `compute.routes` > global `StudioState` > YAML default.
- **4 Routing Presets (`routing_presets.py`):**
  - `budget_batch_runpod` *(default)*: LLM & critic on OpenRouter; image/video/voice/lipsync/transcribe/repair on RunPod Spot; FFmpeg local.
  - `api_only_openrouter`: Everything via OpenRouter APIs (zero GPU setup).
  - `free_colab`: Sends jobs to a free Google Colab T4 / TPU v5e-1 Drive mailbox, failing over to OpenRouter if offline.
  - `custom`: Set each of the 8 tasks (`llm`, `critic`, `image`, `video`, `voice`, `lipsync`, `transcribe`, `repair`) individually.
- **RunPod wallet safety:** Ephemeral pods always use REST API v2 (`volumeInGb: 0`), terminate with `DELETE /v2/pods/{id}`, enforce `max_session_usd` (default `$5.00`), run a Dead-Man Switch watchdog, and trap `EXIT` to delete themselves.

---

## 14. Quick Start (Local, Docker, or Fresh Clone)

### Prerequisites
- Python `3.11+` (`venv/`), FFmpeg + `ffprobe`, Node.js `20+` + `npm`
- Optional: Redis (only for the Shorts Farmer background scheduler), Docker & Compose, Tailscale (for private phone access)

### Option A: Local Venv (Fastest Dev Loop)
```bash
cp .env.example .env
# Set OPENROUTER_API_KEY and CONTROL_API_BEARER_TOKEN in .env

# Build the landing page + 12-screen PWA into client/dist/
cd client && npm ci && npm run build && cd ..

# Start the Control API + built PWA
source venv/bin/activate
PYTHONPATH=app python -m control_api.main
# Landing page: http://127.0.0.1:8080/
# Studio PWA:   http://127.0.0.1:8080/app/
```

### Option B: Docker Compose
```bash
cp .env.example .env
docker compose up -d redis control_api
# Add `worker scheduler` to enable autonomous Shorts Farmer runs
```

> Moving from another machine? Back up `output/channels/`, any custom `universes/`, and `topics/shorts_*.txt` separately — git intentionally excludes secrets and runtime files.

---

## 15. Everyday CLI Commands

```bash
# Readiness & channels
SKIP_BUILD=1 ./run.sh setup --channel TOPICSDIGEST
SKIP_BUILD=1 ./run.sh channels list
./run.sh channels activate TOPICSDIGEST
./run.sh channels claim --channel TOPICSDIGEST --universe <U>

# Shorts & Long-Form
./run.sh run --pipeline shorts --channel TOPICSDIGEST --from-file
./run.sh run --pipeline long --niche philosophy --channel TOPICSDIGEST

# Cinema universes & episodes
./run.sh universe init my_saga --channel TOPICSDIGEST --story-mode limited_series --planned-episodes 3
./run.sh movie estimate --universe my_saga --character maya --profile movie_16x9 --duration-min 11
./run.sh produce --brief "Episode 1 brief..." --universe my_saga
./run.sh movie approve --universe my_saga --run-id <ID>
./run.sh movie review --universe my_saga --run-id <ID>
./run.sh movie approve-repair --universe my_saga --run-id <ID>

# Ephemeral RunPod batch queue
./run.sh runpod status --channel TOPICSDIGEST
./run.sh runpod enqueue --universe my_saga --run-id <ID>
./run.sh runpod sync --channel TOPICSDIGEST

# Secret-free run traces
PYTHONPATH=app venv/bin/python -m cli.main runs list
PYTHONPATH=app venv/bin/python -m cli.main runs trace --run-id <run_id>
```

For the full list of CLI commands, REST endpoints, and config keys, see **[`docs/SYSTEM_REFERENCE.md`](docs/SYSTEM_REFERENCE.md)**.

---

## 16. Verification & Safety Checks

Before committing any change, run the full 3-layer gate:

```bash
npm --prefix client run build   # whenever client/ changes
bash harness/verify.sh
```

What `verify.sh` checks:
- **Layer 1 (Static):** Ruff, MyPy, `client/` `tsc --noEmit`, and **9 fitness sensors** (`architecture_fitness`, `token_fitness`, `catalog_fitness`, `canon_yaml_fitness`, `episode_standards_fitness`, `pairing_fitness`, `compute_hub_fitness`, `runpod_safety_fitness`, `client_fitness`).
- **Layer 2 (Tests):** Full PyTest suite (`372 passed` with isolated temp databases and `CLAWUPLOAD_TOPICS_DIR`).
- **Layer 3 (Smoke):** CLI `status` and `list playlists` sanity checks.

---

## 17. Troubleshooting

- **`ModuleNotFoundError: No module named 'control_api'`:** Run local Python commands with `PYTHONPATH=app`.
- **`PermissionError: 'compute_hub/jobs'` (Docker root ownership):** `LocalMailbox` degrades safely to read-only so status polling won't crash. To restore host writes:
  ```bash
  sudo chown -R "$USER:$USER" compute_hub output/topics_processed_topicsdigest.csv
  ```
- **`401 Unauthorized` when signing in to `/app/`:** Verify `CONTROL_API_BEARER_TOKEN` matches between `.env` and the Sign-In box, then restart `control_api`.
- **Blank or blocked iframe in `docs/architecture_viewer.html`:** Open the hub directly in Chrome/Firefox via `file://` or click **Open Full Screen** on any item to launch `assets/archify/<slug>.html` directly in its own tab. Static fallback SVGs live under `assets/svg_files/`.
- **Old data disappeared after upgrading:** Workspaces are now strictly per-channel. Run `./run.sh channels claim --channel <CH> ...` to assign legacy universes, movie runs, or Long queues.

---

## Deeper Reading
- **[System Reference](docs/SYSTEM_REFERENCE.md)** — Complete module, CLI, REST API, and sensor index
- **[LangGraph & Workflow Tracking](docs/LANGGRAPH_AND_WORKFLOW_TRACKING.md)** — Checkpoints, `interrupt()` gates, and `events.jsonl` format
- **[RunPod Setup & Savings](docs/RUNPOD_SETUP_AND_SAVINGS.md)** — Spot GPU choices, R2 free tier, and watchdog safeguards
- **[Compute Hub Guide](docs/COMPUTE_HUB_GUIDE.md)** — Optional free Google Colab T4 / TPU v5e-1 Drive mailbox
- **[Video Compute Pricing Research](docs/RESEARCH_VIDEO_COMPUTE_PRICING.md)** — Primary-source pricing & model benchmarks
- **[Operations Manual](docs/OPERATIONS_MANUAL.md)** · **[Movie Engine](docs/movie_engine.md)** · **[Catalog Schema](docs/studio_catalog_schema.md)**
- **[Agent Manual (`AGENTS.md`)](AGENTS.md)** — Hard invariants and rules governing AI coding agents
