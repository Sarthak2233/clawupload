# ClawUpload — Full System Design

> **From**: Single-file shorts bot  
> **To**: Autonomous multi-format YouTube content studio with Dynamic Control Plane

---

## 1. System Overview

ClawUpload is an autonomous content studio designed to generate and manage YouTube channels (Shorts and Long-form). The system is built on a **Research -> Orchestration -> Execution** lifecycle, now enhanced with a **Dynamic Control Plane** for real-time operational control.

### Core Components
- **Dynamic Control Plane (CLI):** The central command center (`app/cli`) managing the `StudioState`, target channels, and selective Shorts modes.
- **Pipeline Engines:** Specialized logic for `Shorts` (supporting both `rss_digest` news summaries and `non_rss` custom prompt tutorials/stories) and `Long-form` (Niche-driven, universally available to all channels).
- **Service Layer:** Modular services for Content, Media, Video, and YouTube integration (with multi-channel OAuth discovery).
- **State & BYOK Secrets:** Persistent JSON-based state (`output/studio_state.json`) and BYOK Omni Settings (`output/operator_secrets.json`) that allow zero-touch VPS deployments without `.env` secrets.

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
       ├── ShortsPipeline (rss_digest | non_rss)
       └── LongVideoPipeline (niche-driven, any channel)
                │
                ├─────────────────────────────────────────┐
                ▼                                         ▼
      [ Media Generation ]                      [ Video Assembly ]
       ├── OpenRouter (Script/Images)            ├── FFmpeg / MoviePy
       ├── XTTS / gTTS (Voice)                   └── Subtitle Engine
       └── Background Music Mix
                │
                ▼
      [ YouTube Service (Multi-Channel) ]
       ├── Metadata Builder & Playlist Manager
       └── Strict OAuth Uploader (<CHANNEL> Suffix / BYOK)
```

---

## 3. Configuration Hierarchy

The system uses a layered configuration approach to ensure both technical stability and operational flexibility.

1. **Technical Defaults (`app/configs/pipelines.yaml`):** Fixed settings like resolution, fps, codecs, and parallel worker counts.
2. **Playlist Structures (`app/configs/playlists.yaml`):** Define the "channels" and content styles (tags, templates, categories).
3. **Dynamic State (`StudioState`):** Active settings managed via CLI (default domains, niches, global pauses).
4. **BYOK Omni Settings (`output/operator_secrets.json`):** Dynamic app-managed credentials store for multi-channel profiles without needing `.env`.
5. **Environment (`.env`):** Optional static secrets with strict channel suffixing (`YOUTUBE_ACCESS_TOKEN_JSON_<CHANNEL>`).

---

## 4. Operational Workflows

### Manual Control
Users can override any setting at runtime using the CLI or select options interactively:
```bash
# Interactive channel and content type menu:
studio run --pipeline shorts

# Direct script override for a specific channel and non-RSS tutorial:
studio run --pipeline shorts --channel TECH --content-type non_rss --topic "Vim Shortcuts"
```

### Dynamic Adjustment
Change the behavior of the deployed server without restarts:
`studio config set active_configurations.shorts.default_domain space`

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
