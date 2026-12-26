# ClawUpload — Full System Design

> **From**: Single-file shorts bot  
> **To**: Autonomous multi-format YouTube content studio with Dynamic Control Plane

---

## 1. System Overview

ClawUpload is an autonomous content studio designed to generate and manage YouTube channels (Shorts and Long-form). The system is built on a **Research -> Orchestration -> Execution** lifecycle, now enhanced with a **Dynamic Control Plane** for real-time operational control.

### Core Components
- **Dynamic Control Plane (CLI):** The central command center (`app/cli`) managing the `StudioState`, target channels, and topic-file / `--topic` Shorts runs.
- **Pipeline Engines:** `Shorts` (`shorts_idea`), `Long-form` (niche-driven, any channel), and **Movie** (experimental MVP: `movie_pipeline` + `universes/` YAML). Shorts and Long upload to YouTube; movie today stops at local artifacts (see `docs/movie_engine.md`). All three can use shared `composer.create_video` with profile-specific options.
- **Studio catalog:** `app/services/studio_catalog` (`clawupload_studio.db`) — publish reuse for Shorts/Long and cinema indexing for movie runs; import only via `services.studio_catalog.api`.
- **Service Layer:** Modular services for Content (including **topic_store**), Media, Video, Cinema, Universe registry, and YouTube integration (multi-channel OAuth discovery).
- **State & BYOK Secrets:** Persistent JSON-based state (`output/studio_state.json`) and BYOK Omni Settings (`output/operator_secrets.json`) that allow zero-touch VPS deployments without `.env` secrets.
- **Control API (bootstrap):** `app/control_api` — dev-only cinema/catalog routes; production phone remote API is phased in `harness/state/phases.json` (P2–P4).

---

## 2. Target Architecture

![ClawUpload System Overview](assets/svg_files/system_overview.svg)

```
       [ User / Scheduler ]
                │
                ▼
      [ Dynamic Control Plane ] <───> [ StudioState & BYOK Secrets ]
                │
                ▼
      [ Pipeline Orchestrator ]
       ├── ShortsPipeline (shorts_idea — topic file / --topic)
       ├── LongVideoPipeline (niche-driven, any channel)
       └── MoviePipeline (universe YAML + cinema services — MVP)
                │
                ▼
      [ Studio catalog ] ◄── publish + cinema verticals (sqlite DSN)
                │
                ├─────────────────────────────────────────┐
                ▼                                         ▼
      [ Media Generation ]                      [ Video Assembly ]
       ├── OpenRouter (Script/Images/Clips)      ├── composer.create_video
       ├── XTTS / gTTS (Voice)                   │    Shorts: 9:16 + burn_subs
       └── Background Music Mix                  └──  Long: 16:9, no burn
                │
                ▼
      [ YouTube Service (Multi-Channel) ]
       ├── Metadata Builder & Playlist Manager
       └── Strict OAuth Uploader (<CHANNEL> Suffix / BYOK)
```

---

## 3. Configuration Hierarchy

The system uses a layered configuration approach to ensure both technical stability and operational flexibility.

1. **Technical Defaults (`app/configs/pipelines.yaml`):** Fixed settings like resolution, fps, codecs, and parallel worker counts (`shorts_idea` profile).
2. **Playlist Structures (`app/configs/playlists.yaml`):** Define Shorts **channels** (`TECH`, `KIDS`, `GENERAL`) with `topics_file` paths, and Long niches (tags, templates, categories).
3. **Dynamic State (`StudioState`):** Active settings managed via CLI (`active_configurations.shorts.default_channel`, `default_topics_file`, long niches, global pauses).
4. **BYOK Omni Settings (`output/operator_secrets.json`):** Dynamic app-managed credentials store for multi-channel profiles without needing `.env`.
5. **Environment (`.env`):** Optional static secrets with strict channel suffixing (`YOUTUBE_ACCESS_TOKEN_JSON_<CHANNEL>`) and `CLAWUPLOAD_ACTIVE_CHANNEL`.

---

## 4. Operational Workflows

### Manual Control
Users can override any setting at runtime using the CLI or select options interactively:
```bash
# Interactive channel + Shorts topic source (file vs single topic):
studio run --pipeline shorts

# Next topic from topics/shorts_TECH.txt:
studio run --pipeline shorts --channel TECH --from-file

# One-shot topic override:
studio run --pipeline shorts --channel TECH --topic "Vim Shortcuts"
```

### Dynamic Adjustment
Change the behavior of the deployed server without restarts:
```bash
studio config set active_configurations.shorts.default_channel TECH
```

### Maintenance
- `studio status`: Real-time visibility into generated content and settings.
- `studio cleanup`: automated purging of the `temp/` directory.

---

## 5. Deployment Topology (Bigger Picture)

ClawUpload is designed for a **Distributed Service Architecture**. This allows for cost-efficient scaling by separating high-performance GPU tasks from general orchestration.

### Scaled Infrastructure Diagram

```
[ Management Plane (Local/CPU VPS) ]           [ Generation Plane (GPU Instances) ]
│                                              │
├── Studio CLI (Typer/Rich)                    ├── XTTS v2 API Server (scripts/start_xtts_api.py)
├── Scheduler (APScheduler)                    ├── FFmpeg Video Rendering
└── Task Queue (Redis/Celery) <─── Network ───>└── Model Inference
                                  (HTTP)
```

### High Availability Considerations
- **Voice Service:** The XTTS server can be hosted on a dedicated spot instance. The studio will automatically fallback to gTTS (CPU) if the GPU service becomes unreachable.
- **State Synchronization:** In distributed environments, the `/app/output` and `/app/voices` volumes should be shared via a network filesystem (e.g., EFS) or synced via object storage (e.g., S3).

---

## 6. Migration History (v1 → v2)
- **Refactored** from a monolithic script to a modular service-oriented architecture.
- **Introduced** the `StudioState` to replace rigid environment-variable configurations.
- **Implemented** a Typer-based CLI with Rich formatting for professional orchestration.
- **Consolidated** documentation and simplified the Docker deployment entry points.
- **Unified Shorts** on topic-file / `--topic` (`shorts_idea`); removed RSS digest / content-type modes; shared `composer.create_video` across Shorts and Long.
- **Cinema parallel (M0–M5):** studio catalog, universes mount, movie CLI; phase truth in `harness/state/phases.json` (`partial` M3–M5).
- **Phone remote roadmap (P1+):** Tailscale Control API and Topic Audit — see `phases.json` `tracks.phone_remote`.
