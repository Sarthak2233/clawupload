# ClawUpload Operations Manual

Complete guide to configure, run, and troubleshoot ClawUpload with XTTS voice cloning and automatic playlist organization.

---

## 1. What ClawUpload Does

### Shorts Pipeline (`CLAWUPLOAD_PIPELINE=shorts`)

1. Fetches trending articles from RSS feeds (domain-filtered)
2. Resolves playlist profile based on article domain
3. Writes a 30–45s script via OpenRouter
4. Generates **3 vertical images** via OpenRouter
5. Generates scene-level narration via **XTTS** (or gTTS fallback)
6. Applies emotion-based audio shaping (pauses, pitch, speed)
7. Mixes voiceover with **background music**
8. Stitches images with Ken Burns effect and subtitles
9. Uploads to YouTube with profile-driven metadata
10. **Adds video to domain-specific playlist**

### Long-Form Pipeline (`CLAWUPLOAD_PIPELINE=long`)

1. Generates topic ideas using `topic_generator` prompt (niche-based)
2. Selects topic based on strategy (first/random/ranked)
3. Writes a 3–5 minute script
4. Splits into ~22 scenes with **emotion/pace detection**
5. Generates **silent** video clips for ~30% of scenes
6. Generates still images for remaining scenes
7. Generates per-scene narration via **XTTS** with emotional pacing
8. Applies audio shaping (scene pauses, normalization)
9. Mixes with **background music**
10. Stitches all scenes + subtitles into final video
11. Uploads with profile metadata
12. **Adds video to niche-specific playlist**

---

## 2. First-Time Setup Checklist

### Core Setup

- [ ] Install Docker + Docker Compose
- [ ] Create OpenRouter account: https://openrouter.ai/keys
- [ ] Add OpenRouter credits: https://openrouter.ai/credits
- [ ] Copy `.env.example` → `.env`
- [ ] Set `OPENROUTER_API_KEY`

### YouTube Setup

- [ ] Google Cloud: enable **YouTube Data API v3**
- [ ] Google Cloud: create **OAuth Desktop** client
- [ ] Download `client_secrets.json` to project root
- [ ] Run: `PYTHONPATH=app python scripts/youtube_oauth_setup.py`
- [ ] Paste full token JSON into `YOUTUBE_ACCESS_TOKEN_JSON`
- [ ] **Important:** Include `youtube` scope for playlist management

### Assets

- [ ] Add MP3 files under `assets/music/<mood>/`
  - `finance/`, `techy/`, `general/`, `space/`, `health/`, `documentary/`
- [ ] (Optional) Add speaker WAV under `voices/` for XTTS

### XTTS Setup (Optional)

- [ ] Verify NVIDIA GPU + nvidia-docker2 installed
- [ ] Run: `docker compose -f docker-compose.tts.yml up -d`
- [ ] Verify: `curl http://localhost:8020/health`

### Final Test

- [ ] Run: `./run.sh`

---

## 3. Environment Variables

### Required

| Variable | Description |
|----------|-------------|
| `OPENROUTER_API_KEY` | OpenRouter API key |
| `YOUTUBE_ACCESS_TOKEN_JSON` | Full OAuth JSON with `refresh_token` |

### Pipeline Selection

| Variable | Default | Description |
|----------|---------|-------------|
| `CLAWUPLOAD_PIPELINE` | `shorts` | `shorts` or `long` |
| `CLAWUPLOAD_DOMAIN` | (all) | Shorts: `techy`, `space`, `health`, `finance`, `general` |
| `CLAWUPLOAD_NICHE` | `philosophy` | Long: `philosophy`, `simulation`, `science_mysteries`, `ancient_wisdom` |
| `CLAWUPLOAD_TOPIC` | (generated) | Long: explicit topic override |

### TTS Configuration

| Variable | Default | Description |
|----------|---------|-------------|
| `XTTS_SERVICE_URL` | `http://xtts-service:8020` | XTTS API endpoint |
| `XTTS_SPEAKER_WAV` | (none) | Path to speaker reference WAV |

### Optional

| Variable | Default | Description |
|----------|---------|-------------|
| `LOG_LEVEL` | `INFO` | `DEBUG`, `INFO`, `WARNING`, `ERROR` |
| `OPENROUTER_SCRIPT_MODEL` | `nvidia/nemotron-3-super-120b-a12b:free` | Script generation model |
| `IMAGE_MODEL` | `black-forest-labs/flux-1.2-klein-4b` | Image generation model |

### YouTube Token Format

```json
{
  "token": "ya29....",
  "refresh_token": "1//....",
  "token_uri": "https://oauth2.googleapis.com/token",
  "client_id": "....apps.googleusercontent.com",
  "client_secret": "GOCSPX-....",
  "scopes": [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube"
  ]
}
```

**Note:** Include the `youtube` scope for playlist creation/management.

---

## 4. Run Command Reference

### Shorts Pipeline

```bash
# All domains
CLAWUPLOAD_PIPELINE=shorts ./run.sh

# Specific domain
CLAWUPLOAD_PIPELINE=shorts CLAWUPLOAD_DOMAIN=techy ./run.sh
CLAWUPLOAD_PIPELINE=shorts CLAWUPLOAD_DOMAIN=space ./run.sh
CLAWUPLOAD_PIPELINE=shorts CLAWUPLOAD_DOMAIN=health ./run.sh
CLAWUPLOAD_PIPELINE=shorts CLAWUPLOAD_DOMAIN=finance ./run.sh
CLAWUPLOAD_PIPELINE=shorts CLAWUPLOAD_DOMAIN=general ./run.sh
```

### Long-Form Pipeline

```bash
# Default niche (philosophy)
CLAWUPLOAD_PIPELINE=long ./run.sh

# Specific niche
CLAWUPLOAD_PIPELINE=long CLAWUPLOAD_NICHE=philosophy ./run.sh
CLAWUPLOAD_PIPELINE=long CLAWUPLOAD_NICHE=simulation ./run.sh
CLAWUPLOAD_PIPELINE=long CLAWUPLOAD_NICHE=science_mysteries ./run.sh
CLAWUPLOAD_PIPELINE=long CLAWUPLOAD_NICHE=ancient_wisdom ./run.sh

# Explicit topic
CLAWUPLOAD_PIPELINE=long CLAWUPLOAD_TOPIC="Why we might live in a simulation" ./run.sh
```

### With XTTS

```bash
# Main stack with XTTS profile
./run.sh --with-tts

# Or manually
docker compose --profile tts up --build
```

### Separate TTS Stack

```bash
# Start TTS service on GPU server
docker compose -f docker-compose.tts.yml up -d

# Run main app pointing to TTS
XTTS_SERVICE_URL=http://localhost:8020 ./run.sh
```

### Local Python (No Docker)

```bash
set -a && source .env && set +a
export PYTHONPATH=app
python app/main.py
```

---

## 5. Playlist Routing Reference

### Shorts Playlists (by Domain)

| Domain | Playlist Name | Category |
|--------|---------------|----------|
| techy | Tech Shorts | Science & Technology |
| space | Space Shorts | Science & Technology |
| health | Health Shorts | People & Blogs |
| finance | Finance Shorts | People & Blogs |
| general | General Shorts | News & Politics |

### Long-Form Playlists (by Niche)

| Niche | Playlist Name | Category | Topic Domains |
|-------|---------------|----------|---------------|
| philosophy | Mind Bending Ideas | Education | philosophy, consciousness, existential questions |
| simulation | Simulation Theory | Education | simulation hypothesis, virtual reality |
| science_mysteries | Mysteries of Science | Science & Technology | quantum mysteries, cosmic anomalies |
| ancient_wisdom | Ancient Wisdom | Education | ancient philosophy, lost civilizations |

---

## 6. XTTS Voice Configuration

### Pipeline Config (`app/configs/pipelines.yaml`)

```yaml
voice:
  provider: xtts              # xtts | gtts
  speaker_wav: null           # /app/voices/my_voice.wav
  language: en
  base_speed: 0.95            # Base speaking rate
  xtts_service_url: http://xtts-service:8020
  
  emotion_speed_modifiers:    # Speed adjustment by emotion
    calm: 0.9
    reflective: 0.85
    mysterious: 0.88
    intense: 1.05
    neutral: 1.0
  
  pace_speed_modifiers:       # Speed adjustment by pace
    slow: 0.85
    medium: 1.0
    fast: 1.1
```

### Creating Speaker Reference

For best XTTS results:

1. Record 5-15 minutes of clean audio
2. Remove background noise
3. Normalize volume
4. Export as WAV (16kHz or higher)
5. Place in `voices/` directory
6. Set `XTTS_SPEAKER_WAV=/app/voices/your_voice.wav`

### Fallback Behavior

- If XTTS service unavailable → automatic gTTS fallback
- Logged as: `XTTS service not available, falling back to gTTS`

---

## 7. Log Locations

| Log | Location |
|-----|----------|
| Application log | `logs/app.log` |
| Docker console | `docker compose up` stdout |
| Voice cache | `output/voice_cache/` |
| Playlist cache | `output/playlist_cache.json` |

### Success Path Logs

```
═══════════════════════════════════════════════════════════════
ClawUpload — Auto YouTube Shorts Pipeline
═══════════════════════════════════════════════════════════════
Available domains with unuploaded articles: ['techy', 'space', 'general']
Selecting article from queue …
Selected: 'AI breakthrough...' | source=TechCrunch | domain=techy
Using playlist profile: Tech Shorts (domain=techy)
Routing to playlist: Tech Shorts | style=viral_fast | category=28
Generating script …
Script: This is what happens...
Generating scene images …
Image scene 0 saved to ...
Scene 0: voice generated (xtts, emotion=neutral, pace=medium)
Stitched narration: 32.5 seconds
Mixed with background music (32.5 seconds, mood=techy)
Video created: output/shorts/short.mp4
Upload progress: 100%
Video uploaded successfully. ID: abc123
SUCCESS! https://youtube.com/shorts/abc123
Organizing into playlist: Tech Shorts
Video added to playlist: Tech Shorts
```

---

## 8. Failure Matrix

### Authentication Errors

| Error | Cause | Fix |
|-------|-------|-----|
| `Expecting value: line 1 column 1` | Raw token, not JSON | Use full `YOUTUBE_ACCESS_TOKEN_JSON` |
| `YouTube access token expired` | Token expired, no refresh | Re-run OAuth setup |
| `Insufficient permission` | Missing scope | Add `youtube` scope, re-auth |

### OpenRouter Errors

| Error | Cause | Fix |
|-------|-------|-----|
| `non-retryable (billing)` | No credits | Add credits at openrouter.ai |
| `non-retryable (auth)` | Bad API key | Check `OPENROUTER_API_KEY` |
| `All image generation attempts failed` | All calls failed | Check billing/auth; colored placeholders used |

### XTTS Errors

| Error | Cause | Fix |
|-------|-------|-----|
| `Cannot connect to XTTS service` | Service not running | Start with `--with-tts` or separate stack |
| `XTTS not available, falling back` | Service unreachable | Check `XTTS_SERVICE_URL`; gTTS used |

### YouTube Upload Errors

| Error | Cause | Fix |
|-------|-------|-----|
| `Upload failed — video saved locally` | YouTube API error | Fix OAuth; video at `output/` |
| `Failed to add video to playlist` | Playlist API error | Check `youtube` scope |

---

## 9. Configuration Files

| File | Purpose |
|------|---------|
| `app/configs/playlists.yaml` | Playlist routing profiles |
| `app/configs/pipelines.yaml` | Pipeline technical settings |
| `app/configs/prompts.yaml` | LLM prompt templates |
| `app/configs/styles.yaml` | Visual style definitions |

### Key Settings

**Shorts (`shorts_rss`):**
```yaml
num_images: 3
music_volume_db: -10
voice.provider: xtts
```

**Long-form (`long_idea`):**
```yaml
num_scenes: 22
video_clip_ratio: 0.3
voice.provider: xtts
voice.base_speed: 0.95
```

---

## 10. Security Notes

- Never commit `.env` or `youtube_token.json`
- Rotate keys if exposed
- Restrict OAuth client to Desktop type
- Use refresh tokens, not short-lived access tokens
- XTTS service should not be exposed publicly

---

## 11. Verification Checklist

### After Setup

- [ ] `./run.sh` starts without env errors
- [ ] Logs show `Selecting article from queue`
- [ ] Images generated (not placeholders)
- [ ] Audio has voice + music
- [ ] Upload succeeds
- [ ] Video appears in correct playlist

### After XTTS Setup

- [ ] `curl http://localhost:8020/health` returns OK
- [ ] Logs show `voice generated (xtts, ...)`
- [ ] Voice quality sounds cloned (if speaker_wav set)

### Long-Form Specific

- [ ] Topics generated (not using fallback)
- [ ] Scenes have emotion/pace logged
- [ ] Silent video clips requested (`generate_audio=false`)
- [ ] Final video has gTTS/music (not model audio)

---

*ClawUpload Operations Manual — v2.0 (XTTS + Playlist Edition)*
