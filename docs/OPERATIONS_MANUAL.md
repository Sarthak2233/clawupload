# ClawUpload Operations Manual

Complete guide to configure, run, and troubleshoot the ClawUpload autonomous studio.

---

## 1. System Overview

ClawUpload features a **Dynamic Control Plane** that allows you to manage multiple YouTube Pipelines (Shorts and Long-form) from a single command center.

### Core Pipelines
- **Shorts:** RSS-driven, viral content (30-45s).
- **Long-form:** Topic-driven documentaries (3-5 min) with AI video clips.

---

## 2. Setup & Configuration

### Prerequisites
- Docker & Docker Compose
- OpenRouter API Key
- YouTube Data API v3 enabled (OAuth 2.0 Desktop credentials)

### Step 1: Environment Essentials
Copy `.env.example` to `.env` and fill in:
- `OPENROUTER_API_KEY`
- `YOUTUBE_ACCESS_TOKEN_JSON`

### Step 2: YouTube OAuth Setup
If you don't have the token JSON yet:
1. Place `client_secrets.json` in the root.
2. Run: `PYTHONPATH=app python scripts/youtube_oauth_setup.py`
3. Copy the output JSON into your `.env`.

---

## 3. The Studio CLI (Command Center)

All operations are handled via the `./run.sh` wrapper, which invokes the `studio` CLI inside Docker.

### Essential Commands

| Command | Usage |
|---------|-------|
| `status` | View current studio settings and recent activity. |
| `list playlists` | See all configured YouTube channels and their routing. |
| `list domains` | See available Shorts domains (techy, space, etc). |
| `list niches` | See available Long-form niches (philosophy, etc). |
| `run` | Trigger a manual pipeline execution. |
| `config get` | View the current dynamic state of the studio. |
| `config set` | Update settings (e.g., `active_configurations.shorts.default_domain`). |
| `cleanup` | Purge the `temp/` folder. |

---

## 4. Execution Examples

### Running Pipelines
```bash
# Run the default shorts pipeline
./run.sh run --pipeline shorts

# Run shorts for a specific domain
./run.sh run --pipeline shorts --domain techy

# Run long-form for a specific niche with a topic override
./run.sh run --pipeline long --niche simulation --topic "Evidence for the Matrix"
```

### Dynamic Configuration (No Restart Needed)
```bash
# Change the default long-form niche globally
./run.sh config set active_configurations.long.default_niche ancient_wisdom

# Pause all studio activity
./run.sh config set runtime_overrides.pause_all_uploads true

# Toggle dry-run mode (no actual uploads)
./run.sh config set runtime_overrides.dry_run true
```

---

## 5. Deployment with XTTS

To use high-quality voice cloning (requires NVIDIA GPU):

1. Start with the TTS profile:
   ```bash
   ./run.sh --with-tts status
   ```

2. Configure the voice provider in the studio state:
   ```bash
   ./run.sh config set voice.provider xtts
   ```

3. (Optional) Provide a reference WAV:
   - Place a WAV file in `voices/my_voice.wav`.
   - Set it: `./run.sh config set voice.speaker_wav /app/voices/my_voice.wav`.

---

## 6. Troubleshooting

### Authentication
- **"Insufficient permission"**: Ensure your `YOUTUBE_ACCESS_TOKEN_JSON` includes the `youtube` scope (required for playlist management).
- **"Token expired"**: Re-run the `youtube_oauth_setup.py` script.

### Media Generation
- **Placeholders in video**: Check your OpenRouter billing status.
- **XTTS falling back to gTTS**: Verify the TTS service is running via `curl http://localhost:8020/health`.

### Logs
- Application logs: `logs/app.log`
- Current run output: `output/shorts/` or `output/long/`

---

*ClawUpload Operations Manual — v2.1 (Dynamic Control Plane Edition)*
