# ClawUpload — Automated YouTube Video Generator

ClawUpload is a containerized pipeline that creates and uploads YouTube videos from trending news (Shorts) or AI-generated philosophy/mind-bending topics (long-form), with XTTS voice cloning and automatic playlist organization.

## Pipeline Modes

| Mode | Trigger | Topics From | Visuals | Voice | Organization |
|------|---------|-------------|---------|-------|--------------|
| **Shorts** | `CLAWUPLOAD_PIPELINE=shorts` | RSS feeds (domain-filtered) | OpenRouter images | XTTS or gTTS | Auto-playlist by domain |
| **Long-form** | `CLAWUPLOAD_PIPELINE=long` | AI topic_generator (niche-based) | Hybrid: silent model clips + images | XTTS with emotion/pace | Auto-playlist by niche |

**Key features:**
- Model-generated video clips are always silent (`generate_audio: false`)
- XTTS voice cloning with scene-level emotional pacing
- Automatic YouTube playlist creation and video organization
- Content-hash caching for narration (avoids re-synthesis)

## Quick Start

### 1. Prerequisites

- [Docker](https://www.docker.com/products/docker-desktop/) with Docker Compose
- [OpenRouter](https://openrouter.ai/keys) API key with credits
- Google Cloud project with **YouTube Data API v3** enabled
- **OAuth 2.0 Desktop** credentials (API keys alone cannot upload)
- NVIDIA GPU for XTTS (optional, falls back to gTTS)

### 2. Configure Environment

```bash
cp .env.example .env
# Edit .env with your keys
```

Required variables:

```env
OPENROUTER_API_KEY=sk-or-v1-...
YOUTUBE_ACCESS_TOKEN_JSON={"token":"...","refresh_token":"...","token_uri":"...","client_id":"...","client_secret":"...","scopes":["https://www.googleapis.com/auth/youtube.upload","https://www.googleapis.com/auth/youtube"]}
```

### 3. YouTube OAuth Setup (First Time)

1. Google Cloud Console → **APIs & Services** → enable **YouTube Data API v3**
2. Create **OAuth 2.0 Client ID** (Desktop app) → save as `client_secrets.json`
3. Run locally:

```bash
PYTHONPATH=app python scripts/youtube_oauth_setup.py
```

4. Copy `youtube_token.json` contents into `YOUTUBE_ACCESS_TOKEN_JSON` in `.env`

### 4. Add Assets

**Background music:**
```bash
mkdir -p assets/music/{finance,techy,general,space,health,documentary}
# Add MP3 files to each mood folder
```

**Voice reference (optional, for XTTS):**
```bash
mkdir -p voices
# Add speaker reference WAV (5-15 seconds, clean audio)
```

### 5. Run

See [Run Command Matrix](#run-command-matrix) below for all modes.

---

## Run Command Matrix

### Shorts Pipeline (RSS-driven)

```bash
# All domains (picks random article from any domain)
CLAWUPLOAD_PIPELINE=shorts ./run.sh

# Filter by domain
CLAWUPLOAD_PIPELINE=shorts CLAWUPLOAD_DOMAIN=techy ./run.sh
CLAWUPLOAD_PIPELINE=shorts CLAWUPLOAD_DOMAIN=space ./run.sh
CLAWUPLOAD_PIPELINE=shorts CLAWUPLOAD_DOMAIN=health ./run.sh
CLAWUPLOAD_PIPELINE=shorts CLAWUPLOAD_DOMAIN=finance ./run.sh
CLAWUPLOAD_PIPELINE=shorts CLAWUPLOAD_DOMAIN=general ./run.sh
```

### Long-Form Pipeline (Topic Generator)

```bash
# Default niche (philosophy/mind-bending)
CLAWUPLOAD_PIPELINE=long ./run.sh

# Specific niche
CLAWUPLOAD_PIPELINE=long CLAWUPLOAD_NICHE=philosophy ./run.sh
CLAWUPLOAD_PIPELINE=long CLAWUPLOAD_NICHE=simulation ./run.sh
CLAWUPLOAD_PIPELINE=long CLAWUPLOAD_NICHE=science_mysteries ./run.sh
CLAWUPLOAD_PIPELINE=long CLAWUPLOAD_NICHE=ancient_wisdom ./run.sh

# Explicit topic override (bypasses topic_generator)
CLAWUPLOAD_PIPELINE=long CLAWUPLOAD_TOPIC="Why the universe might be a simulation" ./run.sh
```

### Docker Compose Commands

```bash
# Main app (with gTTS fallback)
docker compose up --build

# Main app with XTTS service (GPU required)
docker compose --profile tts up --build

# Separate TTS stack (for dedicated GPU server)
docker compose -f docker-compose.tts.yml up -d
XTTS_SERVICE_URL=http://localhost:8020 docker compose up --build
```

---

## Validation Checklist

Run through this checklist before production use:

### Environment

- [ ] `.env` created from `.env.example`
- [ ] `OPENROUTER_API_KEY` set and has credits
- [ ] `YOUTUBE_ACCESS_TOKEN_JSON` contains valid OAuth JSON
- [ ] Scopes include `youtube.upload` AND `youtube` (for playlist management)

### Assets

- [ ] Background music in `assets/music/<mood>/` folders
- [ ] (Optional) Speaker WAV in `voices/` for XTTS

### Test Runs

```bash
# Test Shorts (single domain)
CLAWUPLOAD_PIPELINE=shorts CLAWUPLOAD_DOMAIN=techy ./run.sh
# Expected: Video uploaded + added to "Tech Shorts" playlist

# Test Long-form (explicit topic)
CLAWUPLOAD_PIPELINE=long CLAWUPLOAD_TOPIC="Test topic" ./run.sh
# Expected: Video uploaded + added to "Mind Bending Ideas" playlist

# Check logs
tail -f logs/app.log
```

### XTTS Validation (if using)

```bash
# Start TTS service
docker compose -f docker-compose.tts.yml up -d

# Check health
curl http://localhost:8020/health
# Expected: {"status": "ok"}

# Test generation
curl -X POST http://localhost:8020/tts_to_file \
  -H "Content-Type: application/json" \
  -d '{"text": "Hello world", "language": "en"}' \
  --output test.wav
```

---

## Configuration Reference

### Playlist Profiles

`app/configs/playlists.yaml` defines routing:

| Type | Domain/Niche | Playlist | Category |
|------|--------------|----------|----------|
| shorts | techy | Tech Shorts | Science & Technology |
| shorts | space | Space Shorts | Science & Technology |
| shorts | health | Health Shorts | People & Blogs |
| shorts | finance | Finance Shorts | People & Blogs |
| shorts | general | General Shorts | News & Politics |
| long | philosophy | Mind Bending Ideas | Education |
| long | simulation | Simulation Theory | Education |
| long | science_mysteries | Mysteries of Science | Science & Technology |
| long | ancient_wisdom | Ancient Wisdom | Education |

### Voice Configuration

`app/configs/pipelines.yaml` → `voice` section:

```yaml
voice:
  provider: xtts              # xtts | gtts
  speaker_wav: null           # Path to reference WAV
  language: en
  base_speed: 1.0
  xtts_service_url: http://xtts-service:8020
  emotion_speed_modifiers:    # Speed by detected emotion
    calm: 0.9
    reflective: 0.85
    mysterious: 0.88
    intense: 1.05
```

### Topic Generator

Long-form topics are generated using the `topic_generator` prompt in `app/configs/prompts.yaml`. Each niche has `topic_domains` that guide generation:

- **philosophy**: consciousness, existential questions, reality and perception
- **simulation**: simulation hypothesis, virtual reality, digital universe
- **science_mysteries**: quantum mysteries, cosmic anomalies, unexplained phenomena
- **ancient_wisdom**: ancient philosophy, lost civilizations, historical mysteries

---

## Outputs

| Type | Location | Notes |
|------|----------|-------|
| Shorts | `output/shorts/short.mp4` | Overwritten each run |
| Long-form | `output/long/long.mp4` | Overwritten each run |
| Logs | `logs/app.log` | Append mode |
| Voice cache | `output/voice_cache/` | Content-hash indexed |
| Playlist cache | `output/playlist_cache.json` | Title → ID mapping |
| Article queue | `output/articles_active.csv` | RSS article tracking |
| Topic history | `output/topics_processed.csv` | Processed topic tracking |

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                        ClawUpload Pipeline                          │
├─────────────────────────────────────────────────────────────────────┤
│                                                                     │
│  [Shorts]                           [Long-form]                     │
│     │                                    │                          │
│     ▼                                    ▼                          │
│  RSS Feeds ───────────────────► Topic Generator                     │
│  (domain-filtered)              (niche-based)                       │
│     │                                    │                          │
│     ▼                                    ▼                          │
│  Script Writer ◄──────────────────► Script Writer                   │
│     │                                    │                          │
│     ▼                                    ▼                          │
│  Scene Builder ◄──────────────────► Scene Builder                   │
│  (images only)                    (emotion/pace metadata)           │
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
│  YouTube Upload + Playlist Manager ◄────┘                           │
│                                                                     │
└─────────────────────────────────────────────────────────────────────┘
```

---

## Troubleshooting

| Symptom | Cause | Fix |
|---------|-------|-----|
| `Expecting value: line 1 column 1` | Raw token instead of JSON | Use full `YOUTUBE_ACCESS_TOKEN_JSON` |
| Image placeholders only | OpenRouter billing/auth | Add credits; check logs for `billing` |
| Upload never starts | Missing OAuth | Run OAuth setup; API key ≠ upload auth |
| Playlist not created | Missing `youtube` scope | Add scope, re-run OAuth setup |
| XTTS not working | Service not running | Start with `docker compose --profile tts up` |
| gTTS fallback always | XTTS service unavailable | Check `XTTS_SERVICE_URL`; verify health endpoint |
| No model video clips | Video job failed | Check credits; increase `video_clip_ratio` |

See [`docs/OPERATIONS_MANUAL.md`](docs/OPERATIONS_MANUAL.md) for the full runbook.

---

## Project Layout

```
app/
  main.py                          # Entry point (pipeline selector)
  core/
    config.py                      # Playlist profile selectors
  configs/
    playlists.yaml                 # Playlist routing profiles
    pipelines.yaml                 # Pipeline technical settings
    prompts.yaml                   # LLM prompt templates
  pipelines/
    shorts_pipeline.py             # RSS → images → stitch → upload
    long_video_pipeline.py         # Topic → hybrid → upload
  services/
    audio/
      voice_generator.py           # XTTS/gTTS scene-level synthesis
      audio_shaper.py              # Post-processing + music mixing
    content/
      scene_builder.py             # Scene splitting + emotion detection
      script_writer.py             # Script + topic generation
    media/
      image_generator.py           # OpenRouter image API
    video/
      long_composer.py             # Hybrid video stitching
      openrouter_video_generator.py
    youtube/
      playlist_manager.py          # Auto-create/insert playlists
      uploader.py                  # Upload + metadata

docker-compose.yml                 # Main app + optional XTTS
docker-compose.tts.yml             # Standalone XTTS stack
voices/                            # Speaker reference WAVs
assets/music/                      # Background music by mood
```
