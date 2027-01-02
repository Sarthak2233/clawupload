# ClawUpload Operations Manual

Single source of truth for operators: **what** each control plane is, **when** to use it, **how** to run it, and **where** files and knobs live.

Agent contribution rules live in [`AGENTS.md`](../AGENTS.md) — this manual is for running the studio, not for coding policy.

---

## 0. Quick decision tree

| You want… | Use this | Exact start |
|-----------|----------|-------------|
| One Shorts video from topics file | Directed CLI run | `./run.sh run --pipeline shorts --channel TECH --from-file` |
| One Shorts video (steered topic) | Directed CLI run | `./run.sh run --pipeline shorts --channel TECH --topic "Three Vim Shortcuts"` |
| One long documentary (steered) | Directed CLI run | `./run.sh run --pipeline long --niche philosophy --prompt-override "…"` |
| Daily Shorts without babysitting | Docker stack + farmer | `docker compose up -d` then `./run.sh scheduler enable` |
| Check if keys / Redis / XTTS work | Studio status / setup | `./run.sh setup` then `./run.sh status` |
| Change active channel without rebuild | Channels CLI / PWA | `./run.sh channels activate TOPICSDIGEST` |
| Force a music bed | CLI or `.env` | `--music-file techy/track.mp3` or `CLAWUPLOAD_INCLUDE_MUSIC_PATH=…` |
| Resume after upload failed | Checkpoint (automatic) | Re-run same `./run.sh run …` |
| Full redo (new script/video) | Clear checkpoint | Delete `temp/channels/<CH>/run_state.json` (or `temp/run_state.json` when unscoped) |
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
| 6 | YAML configs | `app/configs/*.yaml` | Channels, niches, playlists, prompts, pipeline defaults |
| 7 | Checkpoint | `temp/run_state.json` + `temp/images` + `output/shorts` | Resume mid-pipeline after failures |
| 8 | Harness | [`harness/verify.sh`](../harness/verify.sh) | Verify layering/tests before shipping code |

Supporting scripts (not daily control planes):

| Script | When |
|--------|------|
| `PYTHONPATH=app python scripts/youtube_oauth_setup.py` | Mint / refresh YouTube OAuth JSON (local, browser) |
| `PYTHONPATH=app python scripts/start_xtts_api.py` | Standalone GPU XTTS outside Compose |
| `python3 scripts/sync_diagrams.py` or `./run.sh diagrams sync` | Refresh SVG architecture diagrams |

### Roadmap and documentation truth

| Topic | Source of truth |
|-------|-----------------|
| Phase status (P*, M*) | [`harness/state/phases.json`](../harness/state/phases.json) — `status` `done` \| `pending` \| `partial`; use `acceptance_met` / `acceptance_remaining` for partial phases |
| Cursor plans | [`harness/state/PLAN_INDEX.md`](../harness/state/PLAN_INDEX.md) — plans are notes; do not trust YAML todos alone |
| Cinema MVP scope | [`movie_engine.md`](movie_engine.md) |
| Catalog tables | [`studio_catalog_schema.md`](studio_catalog_schema.md) |

**Phone + desktop control plane:** One **Vite + React + TypeScript PWA** in [`client/`](../client/) over **Tailscale** + Control API (bearer + MagicDNS base URL). Studio remote IA: [`harness/state/CONTROL_PLANE_UI.md`](../harness/state/CONTROL_PLANE_UI.md). Topic audit HTTP, isolated per-channel Shorts/Long runs, per-channel Shorts Farmer timers, folder credentials, and cinema approve/resume are on the Control API. Cinema: approvals + VCE (M6/M7).

**Topic queue (CLI, P1):** `./run.sh topics list --channel GENERAL`, `topics audit --channel GENERAL [--snapshot]`, `topics add --channel GENERAL --text "…"`, `topics edit|delete --channel GENERAL --hash <sha256>`, `topics unmark --channel GENERAL --hash <sha256>` (files: `topics/shorts_<CHANNEL>.txt`, `output/topics_processed_<channel>.csv`).

**Cinema parallel (M0–M7):** studio catalog, universes, production harness (M6), VCE pairing (M7), `./run.sh run --pipeline movie` (§15). M3–M7 remain **partial**; movie upload and dialogue TTS are still open. Placeholder visuals remain the offline default.

Implement **one** `pending` or `partial` phase at a time per `how_agents_use_this_file` in phases.json; this manual is operator procedures, not the backlog.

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

**Single Per-Channel Folder Store:**  
- **Per-channel folders (`output/channels/<CHANNEL>/`):** Stores `client_secrets.json`, `youtube_token.json`, `openrouter.key`, and optional `env.json` (gitignored). On read, ClawUpload falls back read-only to `.env` (`YOUTUBE_ACCESS_TOKEN_JSON_<CHANNEL>`, `OPENROUTER_API_KEY`) → root `youtube_token_<CHANNEL>.json` → root `client_secrets.json`. Creating a new channel via **More → Secrets** (`POST /v1/channels`) isolates its client file, token, and `topics/shorts_<CHANNEL>.txt` without overwriting existing channels. `env.json` blocks server/control keys (`CONTROL_API_BEARER_TOKEN`, `PATH`, `HOME`, `CLAWUPLOAD_CHANNEL_SCOPE`, etc.).

For complete multi-channel OAuth and topic-file Shorts setup, see [`docs/multi_channel_operations_guide.md`](multi_channel_operations_guide.md).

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
| Shorts topic queues | `topics/shorts_<CHANNEL>.txt` | `/app/topics/shorts_<CHANNEL>.txt` |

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
./run.sh --with-tts run --pipeline shorts --channel TECH --from-file
./run.sh run --pipeline shorts    # interactive TTY: channel + topic source (file vs --topic)
./run.sh run --pipeline shorts --channel TECH --topic "Three Vim Shortcuts"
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
| `./run.sh setup [--channel CH]` | Per-channel readiness checklist (shares `build_setup_checklist()` with `GET /v1/setup`), plus discovered channels, Redis URL, music moods, and topic files |
| `./run.sh status` | Dashboard: pause flag, scheduler enabled, Redis ping, XTTS health, output counts |
| `./run.sh bash` | Shell in `clawupload` container |

### 4.2 List (read config)

```bash
./run.sh list playlists    # Shorts + Long playlist routing table
./run.sh list channels      # Shorts channels from playlists.yaml (TECH, KIDS, GENERAL)
./run.sh list domains       # Alias of list channels (legacy name)
./run.sh list niches        # Long niches from playlists.yaml
```

### 4.3 Run (directed production)

```bash
./run.sh run --pipeline shorts [--channel NAME] [--from-file | --topic "..."] \
  [--num-scenes N] [--num-images N] [--num-videos N] \
  [--prompt-override "..."] [--music | --no-music] [--music-file REL_OR_ABS]

./run.sh run --pipeline long [--niche NAME] [--topic "..."] [--prompt-override "..."] \
  [--num-scenes N] [--num-images N] [--num-videos N] \
  [--music | --no-music] [--music-file REL_OR_ABS]
```

| Flag | Which pipeline | What |
|------|----------------|------|
| `--pipeline shorts\|long` | both | Required mode selector (default `shorts`) |
| `--channel` | shorts (upload) | e.g. `TECH`, `KIDS`, `GENERAL` — also binds OAuth `_<CHANNEL>` |
| `--from-file` | shorts | Next unprocessed line from `topics/shorts_<CHANNEL>.txt` via topic_store |
| `--topic` | both | Override topic string (Shorts: single idea; Long: also sets `CLAWUPLOAD_TOPIC`) |
| `--niche` | long | e.g. `philosophy`, `simulation`, `science_mysteries`, `ancient_wisdom` |
| `--num-scenes` / `--num-images` / `--num-videos` | both | Hybrid scene counts (images + silent clips) |
| `--prompt-override` | both | Extra instructions for the script writer |
| `--music` / `--no-music` | both | Force background music on/off |
| `--music-file` | both | Explicit bed; must exist under `assets/music` (see §6) |

Channel / niche resolution order for runs:

1. CLI `--channel` / `--niche`
2. Env `CLAWUPLOAD_ACTIVE_CHANNEL` / `CLAWUPLOAD_NICHE`
3. StudioState `active_configurations.active_channel_id` / `…long.default_niche`
4. Discovered channel (`output/channels/` or `.env` suffixes), then legacy `active_configurations.shorts.default_channel` if present

Shorts topic source: `--topic` wins as a one-shot override; otherwise `--from-file` (or interactive default) pulls the next line from the channel topics file / `default_topics_file`.

### 4.4 Config (StudioState)

```bash
./run.sh config get
./run.sh config get scheduler.enabled
./run.sh config set scheduler.enabled false
./run.sh channels activate TOPICSDIGEST
./run.sh config set voice.provider xtts
./run.sh config set voice.xtts_service_url http://xtts-service:8020
./run.sh config set audio.include_music true
./run.sh config set audio.music_path techy/bed.mp3
./run.sh config reset          # interactive confirm → defaults
```

Useful keys (dot notation):

| Key | Meaning |
|-----|---------|
| `scheduler.enabled` | Global master kill-switch for all channel farmer timers (`false` by default) |
| `scheduler.channels.<CH>` | Independent per-channel Shorts Farmer profile (`enabled`, `mode`, `interval_minutes` / `cron`, `active_window`, `keep_alive`, `max_runs_per_day`, `skip_if_paused`) |
| `active_configurations.active_channel_id` | Active channel (single source of truth across CLI, API, and PWA) |
| `active_configurations.shorts.default_topics_file` | Optional override path for topics file |
| `active_configurations.shorts.max_duration_seconds` | Shorts upload cap in seconds (default/max `180`) |
| `channel_profiles.<CH>.*` | Per-channel overrides for voice, audio, shorts, long, and runtime settings |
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

### 4.5 Scheduler (per-channel Shorts Farmer)

```bash
./run.sh scheduler status [--channel CH]          # global switch + channel timer + heartbeat
./run.sh scheduler configure --channel CH \
  --interval 180 --window 09:00-21:00 \
  --days mon,tue,wed,thu,fri --tz UTC \
  --keep-alive manual --max-per-day 2
./run.sh scheduler enable --channel CH            # enable one channel (no auto-enable)
./run.sh scheduler enable                         # global master kill-switch
./run.sh scheduler disable --channel CH           # pause one channel
./run.sh scheduler disable                        # stop every channel immediately
./run.sh worker                                   # foreground Celery worker (usually use Compose instead)
```

Farmer is **Shorts only** and **strictly user-controlled** (`enabled: false`, `keep_alive.mode: "manual"` by default). Legacy `playlists.yaml` `schedule:` entries never auto-enable channels. Long-form stays directed. Each Celery job runs in an isolated per-channel subprocess (`python -m control_api.run_worker`) with `CLAWUPLOAD_CHANNEL_SCOPE=<CH>`.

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
| `control_api` | FastAPI `/v1/*` + built PWA `/app/` (`:8080`, Tailscale-private) | `docker compose up -d control_api` |
| `redis` | Broker/backend for Celery | `docker compose up -d` |
| `worker` | Celery executes Shorts tasks in isolated subprocesses | `docker compose up -d` |
| `scheduler` | Persistent 15s APScheduler loop + heartbeat writer | `docker compose up -d` |
| `xtts-service` | GPU voice (profile `tts`) | `./run.sh --with-tts …` or `docker compose --profile tts up -d` |

**Autonomous Shorts farmer checklist**

1. `docker compose up -d redis worker scheduler control_api`
2. `./run.sh status` → Redis Online
3. Configure channel schedule via **Health & Farmer** or `./run.sh scheduler configure --channel <CH> …`
4. Enable that channel (`./run.sh scheduler enable --channel <CH>`) and then enable the global kill-switch (`./run.sh scheduler enable`)
5. `./run.sh scheduler status --channel <CH>` → confirm heartbeat live and next runs previewed

**When not to use farmer:** long documentaries, first-ever smoke test, quota-sensitive days, or when you need `--prompt-override` / one-shot `--topic`.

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

### 6.2 Credentials & environment variables

Per-channel secrets live in `output/channels/<CHANNEL>/` (`client_secrets.json`, `youtube_token.json`, `openrouter.key`, optional `env.json`), with read-only fallback to `.env` and root token/client files. `control_api/main.py` auto-loads missing `.env` entries on startup (`load_dotenv_file`, without overriding explicit shell or Docker Compose env vars).

| Variable | Required | Notes |
|----------|----------|-------|
| `OPENROUTER_API_KEY` | yes | Scripts, images, video clips |
| `YOUTUBE_ACCESS_TOKEN_JSON` | yes for upload | Full OAuth JSON + refresh_token (or `_<CHANNEL>` suffix) |
| `XTTS_SERVICE_URL` | no | Default `http://xtts-service:8020` |
| `REDIS_URL` | no | Compose sets `redis://redis:6379/0` |
| `CLAWUPLOAD_INCLUDE_MUSIC` | no | `true`/`false` |
| `CLAWUPLOAD_INCLUDE_MUSIC_PATH` | no | Under music root; quote if needed |
| `CLAWUPLOAD_ACTIVE_CHANNEL` | no | Default Shorts/upload channel when CLI omits `--channel` |
| `CLAWUPLOAD_NICHE` | no | Default long niche when CLI omits `--niche` |
| `CLAWUPLOAD_TOPIC` | no | Topic override for long (and scripts that set it) |

---

## 7. Plane 6 — YAML routing & content knobs

| File | Controls |
|------|----------|
| [`app/configs/playlists.yaml`](../app/configs/playlists.yaml) | Channels → playlists, niches → playlists, tags, titles, `topics_file` |
| [`app/configs/pipelines.yaml`](../app/configs/pipelines.yaml) | Pipeline defaults (`shorts_idea`, `include_music`, scene counts, etc.) |
| [`app/configs/prompts.yaml`](../app/configs/prompts.yaml) | LLM prompt templates |
| [`app/configs/styles.yaml`](../app/configs/styles.yaml) | Visual/edit styles (`viral_fast`, `cinematic`, `documentary`) |

### Shorts channels (current)

| Channel | YouTube playlist | Category | Topics file |
|---------|------------------|----------|-------------|
| `TECH` | Tech Shorts | 28 Science & Technology | `topics/shorts_TECH.txt` |
| `KIDS` | Kids Shorts | 22 People & Blogs | `topics/shorts_KIDS.txt` |
| `GENERAL` | General Shorts | 24 Entertainment | `topics/shorts_GENERAL.txt` |

Pipeline profile: **`shorts_idea`** (topic-file / `--topic` hybrid scenes). Progress is tracked in `output/topics_processed_<channel>.csv`.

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

Typical Shorts stages: `topic_selected` → `script_generated` → `scenes` / media → `video_created` → `uploaded`.

| Situation | Behavior |
|-----------|----------|
| Re-run after upload OAuth failure | Reuses script/images/video if stages + files exist; retries upload |
| Media missing on disk after a stage | Regenerates missing assets; keep dirs between failed uploads |
| Success | Checkpoint cleared; topic marked processed; voice cache cleared |
| Bad script in checkpoint | Delete `temp/run_state.json` (and preferably regenerate video assets) before re-run |
| Want upload-only of existing mp4 | Keep `video_created` + file on disk; fix OAuth; re-run |

**YouTube Shorts shelf:** vertical 9:16 alone is not enough. Keep final duration **≤ ~180 seconds / 3 minutes** (hard cap via pipeline `max_duration_seconds`). Longer uploads still go to the channel/playlist but may not appear under Shorts.

---

## 9. Plane 8 — Harness verification

```bash
bash harness/verify.sh
```

Runs architecture layering sensors, design-token checks, pytest, and light Compose smoke. Use before committing code. This does **not** upload videos.

Agent rules: [`AGENTS.md`](../AGENTS.md).

---

## 10. Pipelines (what each run does)

### Shorts — `./run.sh run --pipeline shorts` (`shorts_idea`)

1. Resolve channel → pick topic via **topic_store** (`topics/shorts_<CHANNEL>.txt` or `--topic`)  
2. Write short idea script (`script_short_idea` / OpenRouter)  
3. **build_scenes** for vertical **9:16** `[1080, 1920]` hybrid stills + silent clips  
4. TTS + optional music mix  
5. Shared **`composer.create_video`** with **burn_subtitles**  
6. Duration cap (≤180s / 3 min, `shorts_idea.max_duration_seconds`)  
7. Upload + create/add playlist  
8. **mark_topic_processed** → `output/topics_processed_<channel>.csv`

### Long — `./run.sh run --pipeline long`

1. Generate/select topics for niche  
2. Write long script  
3. Scene build (emotion/pace)  
4. Hybrid images + optional silent clips (**16:9** / 1920×1080)  
5. Per-scene voice + music  
6. Shared **`composer.create_video`** **without** burned-in subtitles (use YouTube captions)  
7. Auto-generate YouTube title from script (template fallback), upload, playlist  

Shorts stay **9:16** with burned-in captions. After changing aspect or composer settings, clear `temp/run_state.json` and temp media before a fresh render.

---

## 11. Recipes (exact sequences)

### A. First Shorts smoke test

```bash
./run.sh setup
./run.sh status
./run.sh list channels
./run.sh run --pipeline shorts --channel TECH --from-file
# Watch logs; on success: https://youtube.com/shorts/<id>
# Files: output/shorts/short.mp4, logs/app.log
```

### B. Shorts with forced music bed

```bash
# Host path under assets/music; relative path is fine:
./run.sh run --pipeline shorts --channel TECH --from-file \
  --music-file "techy/your_track.mp3"

# Or set in .env (quoted), then:
./run.sh run --pipeline shorts --channel TECH --topic "Three Vim Shortcuts" --music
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
./run.sh --with-tts run --pipeline shorts --channel TECH --from-file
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
./run.sh run --pipeline shorts --channel TECH --from-file
```

### G. Re-auth YouTube after `invalid_scope`

```bash
PYTHONPATH=app python scripts/youtube_oauth_setup.py
# Paste new JSON into YOUTUBE_ACCESS_TOKEN_JSON (or _TECH) in .env
./run.sh run --pipeline shorts --channel TECH --from-file   # resumes video if checkpoint intact
```

### H. One-shot topic override

```bash
./run.sh run --pipeline shorts --channel KIDS --topic "The Little Star That Could Not Sleep" \
  --num-images 4 --num-videos 2
```

---

## 12. Paths & logs

| Path | Purpose |
|------|---------|
| `topics/shorts_<CHANNEL>.txt` | Shorts topic queues (one idea per line) |
| `output/shorts/` | Assembled Shorts mp4 |
| `output/long/` | Assembled long mp4 |
| `output/studio_state.json` | Dynamic StudioState |
| `output/playlist_cache.json` | Cached YouTube playlist IDs |
| `output/topics_processed_<channel>.csv` | Shorts topic progress (per channel) |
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
| `invalid_scope: Bad Request` | Refresh token / scope mismatch | Re-run `youtube_oauth_setup.py`; replace `YOUTUBE_ACCESS_TOKEN_JSON[_CHANNEL]` |
| `Music path error` / must be under … | Path outside `assets/music` or missing file | Use path under music root; quote spaces/parens in `.env` |
| `.env: syntax error near unexpected token '('` | Unquoted path with `()` | Quote: `CLAWUPLOAD_INCLUDE_MUSIC_PATH="…"` |
| Upload OK but not on Shorts shelf | Duration > ~180s (or not vertical) | Clear checkpoint; regenerate shorter script/audio |
| Images regenerate every run | Files missing under `temp/images` | Confirm resume logs; keep dir between failed uploads |
| Redis Offline in `status` | Compose not up | `docker compose up -d` |
| XTTS Offline (gTTS fallback) | No TTS profile / no GPU service | `./run.sh --with-tts …` or point `voice.xtts_service_url` |
| `Insufficient permission` | Missing `youtube` manage scope | Re-OAuth with upload + youtube scopes |
| OpenRouter billing / empty JSON | No credits or bad key | Fund OpenRouter; fix `OPENROUTER_API_KEY` |
| `GH001: Large files` on push | Committed `short.mp4` | Remove from git; keep under `output/` only (gitignored) |
| Scheduler enabled, no jobs | No cron/schedule wiring for channels | Check `scheduler status`; add `schedule` on channel playlists in YAML |
| Playlist created, video not Shorts | Same as duration issue | Shorten; keep `#Shorts` in title/description as metadata only |
| Wrong channel OAuth | Missing `YOUTUBE_ACCESS_TOKEN_JSON_<CHANNEL>` | Mint channel token; set `CLAWUPLOAD_ACTIVE_CHANNEL` or `--channel` |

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

## 15. Movie / Universe pipeline (MVP + production harness)

Canon YAML lives under `universes/<id>/`. Product vision: [PRODUCT_LENS.md](PRODUCT_LENS.md). Inner harness: [harness/state/PRODUCTION_HARNESS.md](../harness/state/PRODUCTION_HARNESS.md).

**Episode defaults** (`phases.json` → `episode_standards`):

| Profile | Default duration | Typical use |
|---------|------------------|-------------|
| `movie_16x9` | **660s** (10–12 min band 600–720) | Serialized YouTube episodes |
| `movie_9x16` | **210s** (chapter band 180–240; max 300) | Vertical universe teasers |

### Stub vs production visuals

| Mode | Env | Behavior |
|------|-----|----------|
| **Stub (default)** | `CLAWUPLOAD_CINEMA_VISUAL_BACKEND=placeholder` | Placeholder stills + composer MP4 |
| **OpenRouter** | `CLAWUPLOAD_CINEMA_VISUAL_BACKEND=openrouter` + `OPENROUTER_API_KEY` | Real stills; clips when video API succeeds (via `services/studio_media`) |
| **ComfyUI** | `comfyui` + `COMFYUI_BASE_URL` + workflow JSON | Local stills for `full` continuity only |

Beat sheet: LLM via `cinema_beat_sheet` prompts when `OPENROUTER_API_KEY` is set; set `CLAWUPLOAD_CINEMA_BEAT_STUB=1` to force deterministic stub. Repair max attempts per shot: `CLAWUPLOAD_CINEMA_REPAIR_MAX` (default 2).

### Visual continuity env

| Variable | Values | Notes |
|----------|--------|--------|
| `CLAWUPLOAD_CONTINUITY_MODE` | `off` \| `lite` \| `full` | Default `lite` |
| `CLAWUPLOAD_CINEMA_VISUAL_BACKEND` | `placeholder` \| `openrouter` \| `comfyui` | Router override |
| `COMFYUI_BASE_URL` | Tailscale URL | Required for `full` when ComfyUI host is up |
| `COMFYUI_WORKFLOW_STILL_JSON` | path to exported API workflow | ComfyUI still generation |
| `CLAWUPLOAD_CONTINUITY_ALLOW_DOWNGRADE` | `0`/`1` | Default `0` — block render when `full` and ComfyUI offline |
| `CLAWUPLOAD_REQUIRE_SCRIPT_APPROVAL` | `0`/`1` | Default `1` — block render until Story approved |
| `CLAWUPLOAD_REQUIRE_KEYFRAME_APPROVAL` | `0`/`1` | Default on when `full` |
| `OPENROUTER_IMAGE_MODEL` / `OPENROUTER_VIDEO_MODEL` | model ids | Paired via `app/configs/model_capabilities.yaml` |

Approvals: `./run.sh movie approve --universe U --run-id ID --stage Story`. Resume render: `./run.sh movie resume --universe U --run-id ID --characters … --outfits …`. Cost estimate: `./run.sh movie estimate --duration 90 --scenes 8 --render-mode all_video`. Pass `--profile movie_pilot_90s --render-mode all_video --plot-prompt "Act 2 twist..."` on `run --pipeline movie` for a 90s pilot test inside the \$20 cap. Two-way casting & plot mandates (`M10`): `./run.sh universe cast list|chat|lock|retire|policy` and `./run.sh universe plot list|add|resolve`. Long-form topic queue (`P10`): `./run.sh topics long-list|long-add|long-curate --niche philosophy`. Inspect end-to-end decision/model traces across Shorts, Long, and Movie: `./run.sh runs list` and `./run.sh runs trace --run-id <ID>` (opt-in OTLP mirror via `CLAWUPLOAD_OTEL_ENDPOINT`). Pairing: `./run.sh status` cinema rows or `GET /v1/studio/capabilities`.

| Task | Command |
|------|---------|
| List universes | `./run.sh universe list` |
| Scaffold universe | `./run.sh universe init MY_U --display-name "My Universe"` |
| Add character | `./run.sh universe character add MY_U hero --display-name Hero` |
| Add series arc | `./run.sh universe series add MY_U prelude` |
| **One-instruction produce** | `./run.sh produce --brief "Five minute cinematic documentary…" --universe MY_U --characters hero --outfits hero:default --channel GENERAL` |
| Explicit flags (16:9 episode) | `./run.sh run --pipeline movie --universe MY_U --characters hero --outfits hero:default --profile movie_16x9 --duration 660 --premise "…" --channel GENERAL` |
| Brief from file | Add `--brief-file path/to/brief.txt` (infers duration/profile when omitted) |
| Planning only | Add `--review-only` |
| Catalog publish stats | `./run.sh catalog publish-stats` |
| Publish reuse | Shorts/Long may copy an archived still/clip from any channel when the visual prompt matches exactly, or is similar enough (`catalog.publish` in `pipelines.yaml`). Cinema reuse stays universe-local. |
| Catalog cinema stats | `./run.sh catalog cinema-stats` |

### Control API + unified client (Tailscale)

Keep the Control API on the Tailnet. Do not publish port 8080 on a public interface.

| Step | Command / URL |
|------|----------------|
| API token | Set `CONTROL_API_BEARER_TOKEN` in `.env` (never commit). Non-health routes require `Authorization: Bearer …` unless `CONTROL_API_ALLOW_INSECURE=1`. |
| Compose | `docker compose up -d control_api` after `cd client && npm run build` |
| Start API (dev) | `PYTHONPATH=app python -m control_api.main` (default port `8080`, override `CONTROL_API_PORT`; auto-loads `.env` defaults via `load_dotenv_file` without overriding existing env vars) |
| Build client | `cd client && npm install && npm run build` |
| Serve UI (prod) | Open `http://<vps-magicdns>:8080/app/` — FastAPI mounts `client/dist` when present |
| Client dev | `cd client && npm run dev` — Vite proxies `/v1` to `127.0.0.1:8080` |
| Connection screen | Bearer password (surfaces exact server `401` detail if `CONTROL_API_BEARER_TOKEN` is unset on the server; probes fast `/v1/channels`). Paste a Tailscale MagicDNS URL only when the page is not served by this API. Stored in browser `localStorage` only |
| Setup vs Secrets | **More → Setup** is a read-only readiness checklist (shares `build_setup_checklist()` with `studio setup`) with links to fix each item. **More → Secrets** is the single place to create channels, upload `client_secrets.json`, connect YouTube OAuth, save OpenRouter key, and edit `env.json` overrides. **More → Health & Farmer** hosts per-channel timer controls, voice, Redis, continuity, and maintenance. |
| `control_api` mounts | Compose mounts `./output`, `./topics`, `./universes`, `./assets/music`, `./temp`, `./logs`, `./voices:ro`, and `./client/dist:ro` |
| Phone loop | Unlock → Setup checklist (fix keys/channels in **Secrets**) → Home readiness → Topics CRUD → Produce Shorts/Long → watch run dock |
| Cinema authoring | Cinema → Create universe → Add character → Generate portrait → brief / approvals |
| Channels | `./run.sh channels list` / `./run.sh channels activate TECH`; HTTP `GET /v1/channels`, `POST /v1/channels`, `PUT /v1/channels/{ch}/oauth-client`, `PUT /v1/channels/{ch}/openrouter`, `POST /v1/channels/{ch}/youtube/connect`, `POST /v1/channels/{ch}/youtube/complete` |
| Secrets UI | **More → Secrets** manages the single per-channel folder credential store (`output/channels/<CHANNEL>/`, including `client_secrets.json`, `youtube_token.json`, `openrouter.key`, and optional `env.json`). |
| Laptop XTTS | Run XTTS on the laptop, Tailscale up, set `voice.xtts_service_url` (StudioState) or `XTTS_SERVICE_URL` to `http://<laptop-magicdns>:8020`. Status reports `xtts_online`; offline runs fall back to gTTS (note: `/v1/status` takes ~3.9s while probing an unreachable XTTS host; initial sign-in probes fast `/v1/channels`). |

HTTP surface (bearer unless noted): `GET /v1/health` (no auth), `GET /v1/status`, `GET /v1/setup?channel=`, `GET /v1/voice`, `GET /v1/studio/capabilities`, `GET/POST /v1/channels`, `PUT /v1/channels/active`, `GET /v1/channels/{ch}/credentials`, `PUT /v1/channels/{ch}/oauth-client|openrouter|env`, `DELETE /v1/channels/{ch}/env/{key}`, `POST /v1/channels/{ch}/youtube/connect|complete`, topic audit/CRUD, `POST /v1/runs` (isolated per-channel Shorts/Long subprocess; `409` same-channel duplicate only), `GET /v1/runs`, `GET /v1/runs/{run_id}/trace`, `GET /v1/movie/estimate`, `GET /v1/catalog/channels|niches|playlists|music`, `PUT /v1/catalog/playlists/{kind}/{key}`, `GET/PATCH /v1/config`, `POST /v1/config/reset`, `GET/PUT /v1/scheduler`, `PUT /v1/scheduler/global`, `POST /v1/maintenance/cleanup`, `GET /v1/diagrams`, `POST /v1/diagrams/sync`, `POST /v1/cinema/universes`, `GET /v1/cinema/universes/{id}`, `POST /v1/cinema/universes/{id}/series`, character create, portrait generate, movie list/start/approve/resume. (`/v1/secrets/*` Omni routes were removed.) Cinema CLI: `./run.sh movie approve --universe MY_U --run-id <id> --stage Story`.

Legacy HTML stub [`control_api_universe_ui.html`](control_api_universe_ui.html) is deprecated — use `client/` Cinema and Settings routes.

Stats: `/v1/publish/catalog/stats`, `/v1/cinema/catalog/stats`.

Outputs: `output/movies/<universe>/<run_id>/` — `beat_sheet.json`, `shot_list.json`, `continuity_report.json`, `qc_report.json`, `production_manifest.json`, `manifest.json`, and `final.mp4` when rendered.

---

## 16. Dual-Budget Colab Batch Compute Hub (`colab-compute-hub` branch)

Default compute policy: **zero local AI models** (`COLAB_HUB_SKIP_LOCAL_AI=1`), **Colab Batch Hub first** (`MyDrive/ai-compute-hub/`), **4 boolean per-task route toggles** (`compute_hub.route.{llm,image,video,voice}`), **budget OpenRouter failover** (+ CPU `gTTS` fallback). Precedence: **non-empty env var > `StudioState` > default**. Plain-English guide: [`COMPUTE_HUB_GUIDE.md`](COMPUTE_HUB_GUIDE.md).

```bash
# Check heartbeat, profile, routes, capabilities, writable status & queue counts
./run.sh hub status

# Queue a job manifest explicitly (rejects any secret-like keys automatically)
./run.sh hub export --task comfy_still --prompt "Cinematic desert canyon, 9:16" --job-id canyon_01

# Ingest completed output files / clean stale pending / STOP or resume Colab loop
./run.sh hub ingest --job-id canyon_01 --dest temp/images/
./run.sh hub stop
./run.sh hub resume
./run.sh hub clean --yes

# Auto-canon (zero manual uploads required — M8)
./run.sh universe character canon-pack MY_U hero
./run.sh universe character voice-generate MY_U hero --voice-profile "calm warm baritone detective"
./run.sh universe location add MY_U alley --traits "wet neon brick alley" --lighting "sodium vapor"
./run.sh universe location plate MY_U alley

# Headless VPS <-> Google Drive sync (one-shot or 15s daemon; excludes models/**)
RCLONE_REMOTE=gdrive:ai-compute-hub LOCAL_HUB_DIR=./compute_hub bash scripts/rclone_hub_sync.sh
INTERVAL_SEC=15 RCLONE_REMOTE=gdrive:ai-compute-hub LOCAL_HUB_DIR=./compute_hub bash scripts/rclone_hub_daemon.sh
```

- **Colab notebook:** [`notebooks/gpu_hub_worker.ipynb`](../notebooks/gpu_hub_worker.ipynb) (auto-detects `free_t4`, `free_tpu_v5e1` [LLM-only], `pro_l4`, `pro_a100`; stage-batched VRAM unloading; 30s heartbeat thread; `STOP` sentinel; optional `runtime.unassign()`).
- **Hardware presets:** [`config/colab_hub/profiles.yaml`](../config/colab_hub/profiles.yaml) (default commercial-safe TTS: `qwen3_tts` Apache 2.0; `kokoro`/`zonos` Apache 2.0; `xtts_v2` optional CPML non-commercial).
- **ComfyUI starter templates:** `config/colab_hub/workflows/` (verify node IDs & checkpoint names on live Colab).
- **Fitness sensor:** `python3 harness/sensors/compute_hub_fitness.py` (enforced inside `harness/verify.sh`).
- **Host ownership fix (if Docker created root-owned folders):** `sudo chown -R "$USER:$USER" compute_hub output/topics_processed_topicsdigest.csv`.
- **API:** `GET /v1/compute-hub/status` (bearer-protected) surfaces live profile, routes, capabilities, `STOP`, and `writable` status on **Health & Farmer**.

---

*ClawUpload Operations Manual — single-file operator edition*
