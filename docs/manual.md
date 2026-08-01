# ClawUpload Operations Manual

Complete guide to configure, run, and troubleshoot the ClawUpload autonomous studio with XTTS voice cloning and automatic playlist organization.

---

## 1. What ClawUpload Does

### Shorts Pipeline (`./run.sh run --pipeline shorts`)

1. **Topic Selection:** Pulls the next idea from `topics/shorts_<CHANNEL>.txt` via **topic_store** (`--from-file`), or uses a one-shot `--topic` override.
2. **Channel Routing:** Resolves playlist profile for `TECH` / `KIDS` / `GENERAL` from `playlists.yaml`.
3. **Scripting:** Writes a punchy short idea script via OpenRouter (`script_short_idea`).
4. **Scene Building:** Builds hybrid **9:16** scenes (stills + optional silent clips) via scene_builder.
5. **Visuals:** Generates images and silent video clips via OpenRouter (`--num-images` / `--num-videos` / `--num-scenes`).
6. **Voiceover:** Generates scene-level narration via **XTTS** (or gTTS fallback).
7. **Audio Shaping:** Applies emotion-based audio shaping (pauses, pitch, speed).
8. **Mixing:** Mixes voiceover with **background music** filtered by mood.
9. **Assembly:** Shared **`composer.create_video`** at `[1080, 1920]` with **burned-in subtitles**; duration capped ≤60s.
10. **Upload:** Sends to YouTube with channel-driven metadata.
11. **Organization:** Adds the video to the channel playlist and **mark_topic_processed** (`output/topics_processed_<channel>.csv`).

### Long-Form Pipeline (`./run.sh run --pipeline long`)

1. **Idea Generation:** Generates topics using the `topic_generator` prompt (niche-based).
2. **Topic Selection:** Selects topic based on strategy (first, random, or ranked) — or `--topic` override.
3. **Scripting:** Writes a 3–5 minute comprehensive documentary script.
4. **Scene Building:** Splits into ~22 scenes with **emotion/pace detection**.
5. **Hybrid Visuals:** Generates **silent video clips** for a share of scenes; images for the rest.
6. **Voiceover:** Generates per-scene narration via **XTTS** with emotional pacing.
7. **Audio Shaping:** Applies scene-level pauses and volume normalization.
8. **Mixing:** Blends full narration with curated background music.
9. **Assembly:** Shared **`composer.create_video`** at **16:9** without burned-in subtitles.
10. **Upload:** Sends to YouTube with niche-specific metadata.
11. **Organization:** Adds the video to the correct niche-based playlist.

---

## 2. First-Time Setup Checklist

### Core Setup
- [ ] Install Docker + Docker Compose.
- [ ] Create [OpenRouter](https://openrouter.ai/keys) account and add credits.
- [ ] Copy `.env.example` to `.env` and set `OPENROUTER_API_KEY`.
- [ ] Seed topic lines under `topics/shorts_TECH.txt` (and KIDS / GENERAL as needed).

### YouTube Setup
- [ ] Google Cloud: enable **YouTube Data API v3**.
- [ ] Google Cloud: create **OAuth Desktop** client and download `client_secrets.json`.
- [ ] Run: `PYTHONPATH=app python scripts/youtube_oauth_setup.py`.
- [ ] Paste full token JSON into `YOUTUBE_ACCESS_TOKEN_JSON` (or `YOUTUBE_ACCESS_TOKEN_JSON_TECH`) in `.env`.
- [ ] **Important:** Ensure scopes include `youtube` for playlist management.

### Assets
- [ ] Add MP3 files under `assets/music/<mood>/` (techy, documentary, etc.).
- [ ] (Optional) Add speaker reference WAV under `voices/` for XTTS.

---

## 3. The Studio CLI (Command Center)

All operations are handled via the `./run.sh` wrapper, which invokes the `studio` CLI inside the Docker container. This is your single point of control for the entire project.

### Comprehensive Command Reference

| Group | Command | Usage | Description |
| :--- | :--- | :--- | :--- |
| **System** | `setup` | `./run.sh setup` | Interactive wizard to validate API keys, OAuth, and assets. |
| | `status` | `./run.sh status` | Dashboard showing settings, activity, and service health (Redis, XTTS). |
| | `cleanup` | `./run.sh cleanup` | Purge the `temp/` folder to save disk space. |
| **View** | `list playlists` | `./run.sh list playlists` | Show all configured channels, niches, and routing rules. |
| | `list channels` | `./run.sh list channels` | Show available Shorts channels (`TECH`, `KIDS`, `GENERAL`). |
| | `list domains` | `./run.sh list domains` | Alias of `list channels` (legacy name). |
| | `list niches` | `./run.sh list niches` | Show available Long-form niches from `playlists.yaml`. |
| **Run** | `run` | `./run.sh run [args]` | Trigger a manual pipeline (Shorts or Long-form). |
| | | `--pipeline <name>` | Select `shorts` or `long`. |
| | | `--channel <name>` | Target Shorts / upload channel (`TECH`, `KIDS`, `GENERAL`). |
| | | `--from-file` | Shorts: next topic from `topics/shorts_<CHANNEL>.txt`. |
| | | `--topic "..."` | Topic override (Shorts one-shot or Long). |
| | | `--niche <name>` | Filter Long-form by niche. |
| | | `--num-scenes` / `--num-images` / `--num-videos` | Hybrid scene counts (both pipelines). |
| | | `--prompt-override "..."` | **[CRITICAL]** Direct instructions for the AI script writer. |
| **State** | `config get` | `./run.sh config get` | View the current dynamic state (`studio_state.json`). |
| | `config set` | `./run.sh config set <k> <v>`| Update settings in real-time (e.g., `voice.provider`). |
| **Farmer** | `scheduler status`| `./run.sh scheduler status`| Show background Shorts automation queue and next runs. |
| | `scheduler enable`| `./run.sh scheduler enable`| Activate the autonomous Shorts farmer. |
| | `scheduler disable`| `./run.sh scheduler disable`| Stop the autonomous Shorts farmer. |
| | `worker` | `./run.sh worker` | Manually start the Celery worker (if not using `docker compose`). |

---

## 4. Autonomous Mode (Shorts Farmer)

ClawUpload can run as a fully autonomous "farmer" that produces Shorts based on your defined schedules. 

### ⚠️ CRITICAL WARNINGS
1. **Shorts Only:** The scheduler is intentionally restricted to **Shorts**. Long-form documentaries are high-cost and require human "Directed" control.
2. **Quota Management:** Running autonomously can quickly consume your YouTube API quota and OpenRouter credits. Monitor your usage via `./run.sh status`.
3. **Infrastructure Dependent:** The farmer **requires** the `redis`, `worker`, and `scheduler` containers to be running.
4. **State Persistence:** Autonomy is **disabled by default**. Even if you start the containers, nothing will happen until you run `./run.sh scheduler enable`.
5. **Topics Required:** Farmer jobs pull from each channel's topics file; keep `topics/shorts_<CHANNEL>.txt` stocked.

### How to Activate
1. **Start the Stack:**
   ```bash
   docker compose up -d
   ```
2. **Verify Connectivity:**
   Check the `Infra` section in the status dashboard:
   ```bash
   ./run.sh status
   ```
3. **Enable the Logic:**
   Tell the "Brain" to start triggering tasks:
   ```bash
   ./run.sh scheduler enable
   ```

### When to use Autonomous vs. Directed
- **Use Autonomous (Farmer):** When you want to populate channel playlists from topic files on a schedule without manual intervention.
- **Use Directed (Manual):** For one-shot `--topic` Shorts, or high-quality long documentaries with `--prompt-override`.

---

## 5. Environment Variables Reference

### Required Variables
| Variable | Description |
|----------|-------------|
| `OPENROUTER_API_KEY` | OpenRouter API key for LLM and image calls. |
| `YOUTUBE_ACCESS_TOKEN_JSON` | Full OAuth JSON with `refresh_token` and `youtube` scope (or `_<CHANNEL>` suffix). |

### Infrastructure Defaults
| Variable | Default | Description |
|----------|---------|-------------|
| `XTTS_SERVICE_URL` | `http://xtts-service:8020` | XTTS API endpoint (Docker internal). |
| `LOG_LEVEL` | `INFO` | Logging verbosity (DEBUG, INFO, WARNING, ERROR). |
| `CLAWUPLOAD_ACTIVE_CHANNEL` | (none) | Default Shorts/upload channel when `--channel` is omitted. |

---

## 5. Playlist & Routing Reference

The studio automatically routes content to specific playlists based on the **Channel** (Shorts) or **Niche** (Long-form).

### Shorts (topic-file driven)
| Channel | Playlist Name | YouTube Category | Topics file |
|---------|---------------|------------------|-------------|
| TECH | Tech Shorts | Science & Technology | `topics/shorts_TECH.txt` |
| KIDS | Kids Shorts | People & Blogs | `topics/shorts_KIDS.txt` |
| GENERAL | General Shorts | Entertainment | `topics/shorts_GENERAL.txt` |

### Long-form (Topic-driven)
| Niche | Playlist Name | Category | Topic Domains |
|-------|---------------|----------|---------------|
| philosophy | Mind Bending Ideas | Education | philosophy, consciousness, existential questions |
| simulation | Simulation Theory | Education | simulation hypothesis, virtual reality |
| science_mysteries | Mysteries of Science | Science & Technology | quantum mysteries, cosmic anomalies |
| ancient_wisdom | Ancient Wisdom | Education | ancient philosophy, lost civilizations |

---

## 6. Scaling the Voice Service (Bigger Picture)

For production deployments, it is recommended to decouple the **ClawUpload App** (CPU) from the **XTTS Service** (GPU).

### Standalone Server (Non-Docker / Colab)
If you are running on Google Colab or a bare-metal GPU server without Docker, use the provided wrapper script:
```bash
PYTHONPATH=app python scripts/start_xtts_api.py --port 8020 --device cuda
```
*This will automatically install dependencies, download the model, and start the FastAPI server.*

### Robust Voice Cloning Flow
1. **Preparation:** Place your 5-15s voice sample in `voices/my_voice.mp3` (or `.wav`).
2. **Auto-Conversion:** The studio automatically detects `.mp3` files and converts them to the required `.wav` format for the XTTS engine.
3. **Execution:** The system strictly uses `/app/voices/my_voice.wav` for cloning. If this file is missing when XTTS is active, the run will log a critical error to prevent generic voice generation.

### Distributed Topology
- **Main Studio:** Can run on a small VPS (e.g., AWS t3.medium).
- **Voice Worker:** Runs on a GPU-enabled instance (e.g., AWS g4dn.xlarge).
- **Connection:** Update your studio state to point to the worker:
  `./run.sh config set voice.xtts_service_url http://<gpu-worker-ip>:8020`

---

## 7. Troubleshooting & Logs

### Log Locations
| Log | Location |
|-----|----------|
| Application log | `logs/app.log` |
| Docker console | `docker compose up` stdout |
| Voice cache | `output/voice_cache/` |
| Studio State | `output/studio_state.json` |
| Topic progress | `output/topics_processed_<channel>.csv` |

### Failure Matrix
| Error | Cause | Fix |
|-------|-------|-----|
| `Expecting value: line 1 column 1` | Raw token, not JSON | Use full `YOUTUBE_ACCESS_TOKEN_JSON`. |
| `Insufficient permission` | Missing scope | Add `youtube` scope and re-run OAuth setup. |
| `non-retryable (billing)` | No AI credits | Add credits at openrouter.ai. |
| `Cannot connect to XTTS service` | Service not running | Start with `./run.sh --with-tts`. |
| No topics left | Empty / exhausted topics file | Add lines to `topics/shorts_<CHANNEL>.txt`. |

---

*ClawUpload Operations Manual — v2.3 (Topic-File Shorts Edition)*
