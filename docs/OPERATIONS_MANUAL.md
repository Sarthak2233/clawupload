# ClawUpload Operations Manual

Single source of truth for operators: **what** each control plane is, **when** to use it, **how** to run it, and **where** files and knobs live.

Agent contribution rules live in [`AGENTS.md`](../AGENTS.md) — this manual is for running the studio, not for coding policy.

---

## 0. Quick decision tree

| You want… | Use this | Exact start |
|-----------|----------|-------------|
| One Shorts video now | Directed CLI run | `./run.sh run --pipeline shorts --domain general` |
| One long documentary (steered) | Directed CLI run | `./run.sh run --pipeline long --niche philosophy --prompt-override "…"` |
| Daily Shorts without babysitting | Docker stack + farmer | `docker compose up -d` then `./run.sh scheduler enable` |
| Check if keys / Redis / XTTS work | Studio status / setup | `./run.sh setup` then `./run.sh status` |
| Change default domain without rebuild | StudioState | `./run.sh config set active_configurations.shorts.default_domain techy` |
| Force a music bed | CLI or `.env` | `--music-file techy/track.mp3` or `CLAWUPLOAD_INCLUDE_MUSIC_PATH=…` |
| Resume after upload failed | Checkpoint (automatic) | Re-run same `./run.sh run …` |
| Full redo (new script/video) | Clear checkpoint | Delete `temp/run_state.json` (and usually `temp/images`, `output/shorts/short.mp4`) |
| Pre-commit / agent gate | Harness | `bash harness/verify.sh` |

---

## 1. The eight control planes

```text
Operator
   │
   ├─► 1. ./run.sh          (host wrapper → Docker → studio CLI)
   │         │
   │         └─► 2. Studio CLI (`studio …`)
   │                   │
   │                   ├─► 4. StudioState (output/studio_state.json)
   │                   ├─► 6. YAML configs (app/configs/)
   │                   └─► 7. Checkpoint (temp/run_state.json)
   │
   ├─► 3. Docker Compose    (redis, worker, scheduler, optional xtts)
   ├─► 5. .env              (secrets + music toggles)
   └─► 8. harness/verify.sh (architecture + tests — not video production)
```

| # | Plane | Where on disk | When to use |
|---|--------|---------------|-------------|
| 1 | Host wrapper | [`run.sh`](../run.sh) | Every day-to-day command (builds image, loads `.env`, runs CLI in container) |
| 2 | Studio CLI | [`app/cli/main.py`](../app/cli/main.py) | Runs, status, list, config, scheduler, diagrams |
| 3 | Compose stack | [`docker-compose.yml`](../docker-compose.yml) | Long-lived Redis / Celery worker / scheduler / optional XTTS |
| 4 | StudioState | `output/studio_state.json` | Runtime knobs without rebuilding images |
| 5 | Environment | `.env` (from [`.env.example`](../.env.example)) | API keys, OAuth JSON, music path, Redis/XTTS URLs |
| 6 | YAML configs | `app/configs/*.yaml` | Domains, niches, playlists, prompts, pipeline defaults |
| 7 | Checkpoint | `temp/run_state.json` + `temp/images` + `output/shorts` | Resume mid-pipeline after failures |
| 8 | Harness | [`harness/verify.sh`](../harness/verify.sh) | Verify layering/tests before shipping code |

Supporting scripts (not daily control planes):

| Script | When |
|--------|------|
| `PYTHONPATH=app python scripts/youtube_oauth_setup.py` | Mint / refresh YouTube OAuth JSON (local, browser) |
| `PYTHONPATH=app python scripts/start_xtts_api.py` | Standalone GPU XTTS outside Compose |
| `python3 scripts/sync_diagrams.py` or `./run.sh diagrams sync` | Refresh SVG architecture diagrams |

### Control-plane roadmap (phone remote)

Phased plan for the Tailscale + VPS private phone control plane lives in [`harness/state/phases.json`](../harness/state/phases.json) (v1.3.0): RSS audit, Control API, app microcontrollers, remote laptop XTTS with gTTS fallback, full safe StudioState micro-config (including long `num_scenes` / `num_images`), BYOK append-only Omni secrets profiles, plus shipped long 16:9 / no burned subs / auto title notes. Agents and operators should read that file and implement **one pending phase at a time**; do not treat this manual as the feature backlog.

---

## 2. First-time setup

### 2.1 Prerequisites

- [ ] Docker + Docker Compose installed
- [ ] OpenRouter account with credits → [openrouter.ai/keys](https://openrouter.ai/keys)
- [ ] Google Cloud project with **YouTube Data API v3** enabled
- [ ] OAuth **Desktop** client → download `client_secrets.json` to repo root

### 2.2 Environment

```bash
cp .env.example .env
# Edit .env — set at least:
#   OPENROUTER_API_KEY=...
#   YOUTUBE_ACCESS_TOKEN_JSON=...               (default channel)
#   YOUTUBE_ACCESS_TOKEN_JSON_TECH=...          (multi-channel: TECH channel)
```

**Zero-Touch BYOK Security (Deploying without `.env` secrets):**  
You can deploy ClawUpload on a fresh VPS with an empty `.env` file. By opening your Phone Control Plane / Omni Settings UI, you can add credentials dynamically; ClawUpload stores them in `output/operator_secrets.json` (gitignored) and merges them with `.env` at runtime.

For complete multi-channel OAuth and selective Shorts setup, see [`docs/multi_channel_operations_guide.md`](multi_channel_operations_guide.md).

Quote any value with spaces or parentheses (bash `source .env` and Compose both care):

```bash
CLAWUPLOAD_INCLUDE_MUSIC_PATH="/app/assets/music/philosophy/Whispers of echo (online-audio-converter.com).mp3"
```

### 2.3 YouTube OAuth

1. Place `client_secrets.json` at repo root (gitignored).
2. Locally (outside Docker):

   ```bash
   PYTHONPATH=app python scripts/youtube_oauth_setup.py
   ```

3. Copy `youtube_token.json` contents into `.env` as `YOUTUBE_ACCESS_TOKEN_JSON=…` (prefer double quotes around the JSON).
4. Scopes used by ClawUpload live in [`app/services/youtube/scopes.py`](../app/services/youtube/scopes.py). After changing scopes, **re-run OAuth** and replace the JSON — Console checkboxes alone do not repair an old refresh token.
5. `invalid_scope` on refresh → mint a new token; do not keep requesting invalid analytics scopes.

### 2.4 Assets

| Asset | Path (host) | Path (container) |
|-------|-------------|------------------|
| Mood music beds | `assets/music/<mood>/*.mp3` | `/app/assets/music/<mood>/` |
| Explicit music path | Must be under `assets/music/` | Must be under `/app/assets/music/` |
| Voice clone sample | `voices/` or `app/voices/` (see mount) | `/app/voices/my_voice.wav` (mp3 auto-converted) |

Compose mounts `./voices` → `/app/voices:ro` and `./assets/music` → `/app/assets/music`.

### 2.5 Validate

```bash
./run.sh setup
./run.sh status
```

---

## 3. Plane 1 — `./run.sh` (host wrapper)

**What:** Loads `.env`, optionally enables TTS profile, `docker compose build`, then `docker compose run … studio <args>`.

**When:** Prefer this over calling `studio` on the host.

```bash
./run.sh                          # prints usage
./run.sh status                   # → studio status
./run.sh bash                     # interactive shell in container
./run.sh --with-tts run --pipeline shorts --domain space   # start XTTS profile for this run
./run.sh run --pipeline shorts    # interactive TTY menu: choose target channel and content mode
./run.sh run --pipeline shorts --channel TECH --content-type non_rss --topic "Three Vim Shortcuts"
```

Flags:

| Flag | Effect |
|------|--------|
| `--with-tts` | Passes `--profile tts` so `xtts-service` can start |

Everything after the wrapper is forwarded to the Studio CLI.

---

## 4. Plane 2 — Studio CLI command bible

All examples assume repo root. Inside the container the binary is `studio`.

### 4.1 System

| Command | What it does |
|---------|----------------|
| `./run.sh setup` | Checks OpenRouter key, YouTube token, Redis URL, music mood folders |
| `./run.sh status` | Dashboard: pause flag, scheduler enabled, Redis ping, XTTS health, output counts |
| `./run.sh bash` | Shell in `clawupload` container |

### 4.2 List (read config)

```bash
./run.sh list playlists    # Shorts + Long playlist routing table
./run.sh list domains      # Shorts domains from playlists.yaml
./run.sh list niches       # Long niches from playlists.yaml
```

### 4.3 Run (directed production)

```bash
./run.sh run --pipeline shorts [--domain NAME] [--prompt-override "..."] \
  [--music | --no-music] [--music-file REL_OR_ABS]

./run.sh run --pipeline long [--niche NAME] [--topic "..."] [--prompt-override "..."] \
  [--music | --no-music] [--music-file REL_OR_ABS]
```

| Flag | Which pipeline | What |
|------|----------------|------|
| `--pipeline shorts\|long` | both | Required mode selector (default `shorts`) |
| `--domain` | shorts | e.g. `techy`, `space`, `health`, `finance`, `general` |
| `--niche` | long | e.g. `philosophy`, `simulation`, `science_mysteries`, `ancient_wisdom` |
| `--topic` | long | Override topic string (also sets `CLAWUPLOAD_TOPIC`) |
| `--prompt-override` | both | Extra instructions for the script writer |
| `--music` / `--no-music` | both | Force background music on/off |
| `--music-file` | both | Explicit bed; must exist under `assets/music` (see §6) |

Domain / niche resolution order for runs:

1. CLI `--domain` / `--niche`
2. Env `CLAWUPLOAD_DOMAIN` / `CLAWUPLOAD_NICHE`
3. StudioState `active_configurations.shorts.default_domain` / `…long.default_niche`

### 4.4 Config (StudioState)

```bash
./run.sh config get
./run.sh config get scheduler.enabled
./run.sh config set scheduler.enabled false
./run.sh config set active_configurations.shorts.default_domain techy
./run.sh config set voice.provider xtts
./run.sh config set voice.xtts_service_url http://xtts-service:8020
./run.sh config set audio.include_music true
./run.sh config set audio.music_path techy/bed.mp3
./run.sh config reset          # interactive confirm → defaults
```

Useful keys (dot notation):

| Key | Meaning |
|-----|---------|
| `scheduler.enabled` | Farmer may enqueue jobs when true |
| `active_configurations.shorts.default_domain` | Default Shorts domain |
| `active_configurations.long.default_niche` | Default long niche |
| `active_configurations.long.num_scenes` | Long total scenes (min **8**, default 22) |
| `active_configurations.long.num_images` | Long image scenes (min **4**, ≤ scenes; rest = video clips) |
| `voice.provider` | `gtts` or `xtts` |
| `voice.xtts_service_url` | XTTS base URL |
| `voice.speaker_wav` | Clone reference path in container |
| `audio.include_music` | Default music on/off |
| `audio.music_path` | Default explicit music (still must pass enforce) |
| `runtime_overrides.pause_all_uploads` | Block uploads |
| `runtime_overrides.max_uploads_per_run` | Cap uploads |
| `infrastructure.redis_url` | Redis for Celery / status |

### 4.5 Scheduler (farmer control plane surface)

```bash
./run.sh scheduler status     # enabled flag + next job times
./run.sh scheduler enable     # sets StudioState scheduler.enabled=true
./run.sh scheduler disable    # sets false — stops new triggers
./run.sh worker               # foreground Celery worker (usually use Compose instead)
```

Farmer is **Shorts only**. Long-form stays directed.

### 4.6 Diagrams

```bash
./run.sh diagrams status
./run.sh diagrams sync
```

Interactive viewer: [`docs/architecture_viewer.html`](architecture_viewer.html).

---

## 5. Plane 3 — Docker Compose stack

| Service | Role | Start with |
|---------|------|------------|
| `clawupload` | One-shot CLI / pipeline runs via `./run.sh` | `./run.sh …` |
| `redis` | Broker/backend for Celery | `docker compose up -d` |
| `worker` | Celery executes Shorts tasks | `docker compose up -d` |
| `scheduler` | APScheduler → enqueue Shorts | `docker compose up -d` |
| `xtts-service` | GPU voice (profile `tts`) | `./run.sh --with-tts …` or `docker compose --profile tts up -d` |

**Autonomous Shorts farmer checklist**

1. `docker compose up -d` (redis + worker + scheduler)
2. `./run.sh status` → Redis Online
3. `./run.sh scheduler enable`
4. `./run.sh scheduler status` → inspect jobs
5. Ensure playlist / domain schedules are configured in YAML when you rely on cron-driven jobs; without schedule entries, enable alone may show no jobs

**When not to use farmer:** long documentaries, first-ever smoke test, quota-sensitive days, or when you need `--prompt-override`.

---

## 6. Planes 4–5 — Precedence (state vs env vs CLI)

### 6.1 Music

Priority (highest first):

1. CLI `--music` / `--no-music` and `--music-file`
2. Env `CLAWUPLOAD_INCLUDE_MUSIC` and `CLAWUPLOAD_INCLUDE_MUSIC_PATH`
3. StudioState `audio.include_music` / `audio.music_path`
4. Default: music **on**, mood-based track from `assets/music/<mood>/`

**Enforcement:** any explicit path must:

- Resolve under `MUSIC_BASE_DIR` (`assets/music` locally, `/app/assets/music` in Docker)
- Exist as a file

Otherwise the CLI exits with `Music path error` (no silent mood fallback).

Relative paths are joined under the music root, e.g. `--music-file philosophy/Whispers of echo (online-audio-converter.com).mp3`.

### 6.2 Secrets (env only)

| Variable | Required | Notes |
|----------|----------|-------|
| `OPENROUTER_API_KEY` | yes | Scripts, images, video clips |
| `YOUTUBE_ACCESS_TOKEN_JSON` | yes for upload | Full OAuth JSON + refresh_token |
| `XTTS_SERVICE_URL` | no | Default `http://xtts-service:8020` |
| `REDIS_URL` | no | Compose sets `redis://redis:6379/0` |
| `CLAWUPLOAD_INCLUDE_MUSIC` | no | `true`/`false` |
| `CLAWUPLOAD_INCLUDE_MUSIC_PATH` | no | Under music root; quote if needed |
| `CLAWUPLOAD_DOMAIN` / `CLAWUPLOAD_NICHE` | no | Defaults when CLI omits flags |

---

## 7. Plane 6 — YAML routing & content knobs

| File | Controls |
|------|----------|
| [`app/configs/playlists.yaml`](../app/configs/playlists.yaml) | Domains → playlists, niches → playlists, tags, titles, styles |
| [`app/configs/pipelines.yaml`](../app/configs/pipelines.yaml) | Pipeline defaults (`include_music`, image counts, etc.) |
| [`app/configs/prompts.yaml`](../app/configs/prompts.yaml) | LLM prompt templates |
| [`app/configs/styles.yaml`](../app/configs/styles.yaml) | Visual/edit styles (`viral_fast`, `cinematic`, `documentary`) |

### Shorts domains (current)

| Domain | YouTube playlist | Category |
|--------|------------------|----------|
| `techy` | Tech Shorts | 28 Science & Technology |
| `space` | Space Shorts | 28 |
| `health` | Health Shorts | 22 People & Blogs |
| `finance` | Finance Shorts | 22 |
| `general` | General Shorts | 25 News & Politics |

### Long niches (current)

| Niche | YouTube playlist | Category |
|-------|------------------|----------|
| `philosophy` | Mind Bending Ideas | 27 Education |
| `simulation` | Simulation Theory | 27 |
| `science_mysteries` | Mysteries of Science | 28 |
| `ancient_wisdom` | Ancient Wisdom | 27 |

Edit YAML → rebuild/rerun (`./run.sh` rebuilds). List with `./run.sh list …` to confirm.

---

## 8. Plane 7 — Checkpoint resume & redo

**Where:** `temp/run_state.json`  
**Related assets:** `temp/images/`, `temp/scripts/`, `output/shorts/short.mp4`, `output/long/`

Typical Shorts stages: `articles_selected` → `script_generated` → `images_generated` → `video_created` → `uploaded`.

| Situation | Behavior |
|-----------|----------|
| Re-run after upload OAuth failure | Reuses script/images/video if stages + files exist; retries upload |
| `images_generated` but `temp/images` empty | Logs “Checkpoint images missing on disk; regenerating” |
| Success | Checkpoint cleared; voice cache cleared |
| Bad script in checkpoint | Delete `temp/run_state.json` (and preferably regenerate video assets) before re-run |
| Want upload-only of existing mp4 | Keep `video_created` + file on disk; fix OAuth; re-run |

**YouTube Shorts shelf:** vertical 9:16 alone is not enough. Keep final duration **≤ ~180 seconds** (prefer ~60s). Longer uploads still go to the channel/playlist but may not appear under Shorts.

---

## 9. Plane 8 — Harness verification

```bash
bash harness/verify.sh
```

Runs architecture layering sensors, design-token checks, pytest, and light Compose smoke. Use before committing code. This does **not** upload videos.

Agent rules: [`AGENTS.md`](../AGENTS.md).

---

## 10. Pipelines (what each run does)

### Shorts — `./run.sh run --pipeline shorts`

1. Refresh/select RSS articles for domain  
2. Write digest script (OpenRouter)  
3. Generate scene images  
4. TTS + optional music mix  
5. Assemble vertical video + captions  
6. Upload + create/add playlist  

### Long — `./run.sh run --pipeline long`

1. Generate/select topics for niche  
2. Write long script  
3. Scene build (emotion/pace)  
4. Hybrid images + optional silent clips (**16:9** / 1920×1080)  
5. Per-scene voice + music  
6. Compose **without burned-in subtitles** (use YouTube captions)  
7. Auto-generate YouTube title from script (template fallback), upload, playlist  

Shorts stay **9:16** with burned-in captions. After changing long aspect, clear `temp/run_state.json` and long temp media before a fresh render.

---

## 11. Recipes (exact sequences)

### A. First Shorts smoke test

```bash
./run.sh setup
./run.sh status
./run.sh list domains
./run.sh run --pipeline shorts --domain general
# Watch logs; on success: https://youtube.com/shorts/<id>
# Files: output/shorts/short.mp4, logs/app.log
```

### B. Shorts with forced music bed

```bash
# Host path under assets/music; relative path is fine:
./run.sh run --pipeline shorts --domain techy \
  --music-file "techy/your_track.mp3"

# Or set in .env (quoted), then:
./run.sh run --pipeline shorts --domain techy --music
```

### C. Directed long-form

```bash
# Optional: persist scene/image counts (mins: scenes ≥ 8, images ≥ 4, images ≤ scenes)
./run.sh config set active_configurations.long.num_scenes 12
./run.sh config set active_configurations.long.num_images 8

./run.sh run --pipeline long --niche philosophy \
  --prompt-override "Explain the ship of Theseus in a clear 3-minute narration." \
  --num-scenes 12 --num-images 8
# → 8 AI stills + 4 AI silent clips (CLI overrides StudioState)
```

### D. Shorts with XTTS profile

```bash
# Put reference audio in voices/ (mounted read-only)
./run.sh --with-tts run --pipeline shorts --domain space
# Or set: ./run.sh config set voice.provider xtts
```

### E. Enable autonomous Shorts farmer

```bash
docker compose up -d
./run.sh status
./run.sh scheduler enable
./run.sh scheduler status
# Stop new work:
./run.sh scheduler disable
```

### F. Full content redo after a bad checkpoint

```bash
rm -f temp/run_state.json
rm -rf temp/images temp/scripts
rm -f output/shorts/short.mp4
./run.sh run --pipeline shorts --domain general
```

### G. Re-auth YouTube after `invalid_scope`

```bash
PYTHONPATH=app python scripts/youtube_oauth_setup.py
# Paste new JSON into YOUTUBE_ACCESS_TOKEN_JSON in .env
./run.sh run --pipeline shorts --domain general   # resumes video if checkpoint intact
```

---

## 12. Paths & logs

| Path | Purpose |
|------|---------|
| `output/shorts/` | Assembled Shorts mp4 |
| `output/long/` | Assembled long mp4 |
| `output/studio_state.json` | Dynamic StudioState |
| `output/playlist_cache.json` | Cached YouTube playlist IDs |
| `output/articles_active.csv` | Shorts article queue |
| `output/voice_cache/` | TTS segment cache |
| `temp/run_state.json` | Pipeline checkpoint |
| `temp/images/` | Scene stills (resume assets) |
| `temp/scripts/` | Saved script text |
| `temp/audio/` | Voiceover / mix intermediates |
| `logs/app.log` | Application log |
| `assets/music/<mood>/` | Music library |
| `assets/svg_files/` | Architecture SVGs |

Do **not** commit `output/shorts/*.mp4`, `temp/`, or `logs/` (gitignored). Large mp4s will be rejected by GitHub (>100 MB).

---

## 13. Troubleshooting matrix

| Symptom | Cause | What to do |
|---------|--------|------------|
| `invalid_scope: Bad Request` | Refresh token / scope mismatch | Re-run `youtube_oauth_setup.py`; replace `YOUTUBE_ACCESS_TOKEN_JSON` |
| `Music path error` / must be under … | Path outside `assets/music` or missing file | Use path under music root; quote spaces/parens in `.env` |
| `.env: syntax error near unexpected token '('` | Unquoted path with `()` | Quote: `CLAWUPLOAD_INCLUDE_MUSIC_PATH="…"` |
| Upload OK but not on Shorts shelf | Duration > ~180s (or not vertical) | Clear checkpoint; regenerate shorter script/audio |
| Images regenerate every run | Old bug wiped `temp/images`; or files missing | Confirm resume logs “Reusing N scene images”; keep dir between failed uploads |
| Redis Offline in `status` | Compose not up | `docker compose up -d` |
| XTTS Offline (gTTS fallback) | No TTS profile / no GPU service | `./run.sh --with-tts …` or point `voice.xtts_service_url` |
| `Insufficient permission` | Missing `youtube` manage scope | Re-OAuth with upload + youtube scopes |
| OpenRouter billing / empty JSON | No credits or bad key | Fund OpenRouter; fix `OPENROUTER_API_KEY` |
| `GH001: Large files` on push | Committed `short.mp4` | Remove from git; keep under `output/` only (gitignored) |
| Scheduler enabled, no jobs | No cron/schedule wiring for domains | Check `scheduler status`; configure schedules in playlist config when using farmer |
| Playlist created, video not Shorts | Same as duration issue | Shorten; keep `#Shorts` in title/description as metadata only |

---

## 14. Voice service (optional scale-out)

```bash
# Bare metal / Colab GPU:
PYTHONPATH=app python scripts/start_xtts_api.py --port 8020 --device cuda

# Point studio at it:
./run.sh config set voice.xtts_service_url http://<gpu-host>:8020
./run.sh config set voice.provider xtts
```

Reference clip: place under `voices/`; system targets `/app/voices/my_voice.wav` after conversion.

---

*ClawUpload Operations Manual — single-file operator edition*
