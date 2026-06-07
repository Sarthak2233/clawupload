# ClawUpload — Automated YouTube Content Studio

ClawUpload is a containerized, AI-driven pipeline that creates and uploads YouTube videos. It features a **Dynamic Control Plane** (CLI) for real-time orchestration of Shorts and Long-form content.

## Key Features
- **Dynamic Control Plane:** Manage domains, niches, and global overrides via CLI without restarts.
- **Shorts Pipeline:** RSS-driven, domain-filtered viral content with automated image/voice synthesis.
- **Long-form Pipeline:** Topic-generator driven documentaries with hybrid video clips and emotional pacing.
- **XTTS Voice Cloning:** Scene-level emotional control with high-quality voiceover.
- **Automated YouTube Management:** Auto-playlist creation and video organization.

---

## Quick Start

### 1. Prerequisites
- Docker & Docker Compose
- [OpenRouter](https://openrouter.ai/keys) API Key
- YouTube Data API v3 enabled (OAuth 2.0 Desktop credentials)

### 2. Configure Environment
```bash
cp .env.example .env
# Edit .env with your OPENROUTER_API_KEY and YOUTUBE_ACCESS_TOKEN_JSON
```

### 3. Setup & Run
```bash
# Verify studio status
./run.sh status

# List available configurations
./run.sh list playlists

# Run a pipeline manually
./run.sh run --pipeline shorts --domain techy
```

---

## Studio CLI (Dynamic Control Plane)

The CLI is the primary way to interact with your studio. Inside the Docker container, use the `studio` alias.

| Command | Description |
|---------|-------------|
| `./run.sh status` | Show current settings, activity, and infrastructure health. |
| `./run.sh list [playlists\|domains\|niches]` | List available configuration profiles. |
| `./run.sh config set <key> <value>` | Update settings dynamically (e.g., `active_configurations.shorts.default_domain`). |
| `./run.sh run` | Trigger a pipeline with optional flag overrides. |
| `./run.sh cleanup` | Purge temporary processing files. |

### Dynamic Overrides Example
```bash
# Pause all scheduled uploads
./run.sh config set runtime_overrides.pause_all_uploads true

# Change the default long-form niche
./run.sh config set active_configurations.long.default_niche simulation
```

---

## Configuration Reference

### Pipeline Settings (`app/configs/pipelines.yaml`)
Contains "fixed" technical settings like resolution, fps, and codecs.

### Playlist Profiles (`app/configs/playlists.yaml`)
Defines the structure, tags, and metadata templates for your YouTube channels.

### Prompts & Styles
- `app/configs/prompts.yaml`: LLM templates for scripts and topics.
- `app/configs/styles.yaml`: Visual styling (fonts, positions, animations) per profile.

---

## Deployment

```bash
# Run with XTTS voice cloning (GPU required)
./run.sh --with-tts run --pipeline long

# Inspect the container shell
./run.sh bash
```

See [docs/OPERATIONS_MANUAL.md](docs/OPERATIONS_MANUAL.md) for the full runbook.
