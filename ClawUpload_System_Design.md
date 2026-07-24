# ClawUpload — Full System Design

> **From**: Single-file shorts bot  
> **To**: Autonomous multi-format YouTube content studio with Dynamic Control Plane

---

## 1. System Overview

ClawUpload is an autonomous content studio designed to generate and manage YouTube channels (Shorts and Long-form). The system is built on a **Research -> Orchestration -> Execution** lifecycle, now enhanced with a **Dynamic Control Plane** for real-time operational control.

### Core Components
- **Dynamic Control Plane (CLI):** The central command center (`app/cli`) managing the `StudioState`.
- **Pipeline Engines:** Specialized logic for `Shorts` (RSS-driven) and `Long-form` (Niche-driven).
- **Service Layer:** Modular services for Content, Media, Video, and YouTube integration.
- **State Management:** Persistent JSON-based state (`output/studio_state.json`) that decouples configuration from code.

---

## 2. Target Architecture

![ClawUpload System Overview](assets/svg_files/system_overview.svg)

```
       [ User / Scheduler ]
                │
                ▼
      [ Dynamic Control Plane ] <───> [ StudioState (JSON) ]
                │
                ▼
      [ Pipeline Orchestrator ]
       ├── ShortsRSSPipeline
       └── LongVideoPipeline
                │
                ├─────────────────────────────────────────┐
                ▼                                         ▼
      [ Media Generation ]                      [ Video Assembly ]
       ├── OpenRouter (Script/Images)            ├── FFmpeg / MoviePy
       ├── XTTS / gTTS (Voice)                   └── Subtitle Engine
       └── Background Music Mix
                │
                ▼
      [ YouTube Service ]
       ├── Metadata Builder
       ├── Playlist Manager
       └── OAuth Uploader
```

---

## 3. Configuration Hierarchy

The system uses a layered configuration approach to ensure both technical stability and operational flexibility.

1.  **Technical Defaults (`app/configs/pipelines.yaml`):** Fixed settings like resolution, fps, codecs, and parallel worker counts.
2.  **Playlist Structures (`app/configs/playlists.yaml`):** Define the "channels" (tags, templates, categories).
3.  **Dynamic State (`StudioState`):** Active settings managed via CLI (default domains, niches, global pauses).
4.  **Environment (`.env`):** Only for secrets (API Keys, OAuth Tokens).

---

## 4. Operational Workflows

### Manual Control
Users can override any setting at runtime using the CLI:
`studio run --pipeline shorts --domain finance`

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
