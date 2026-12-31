# ClawUpload Compute Hub & Cinema Realism Guide

Plain-English guide to **how ClawUpload uses Google Colab (Free or Pro) + OpenRouter**, **how config precedence works**, and **how Movies maintain visual & voice consistency without manual uploads**.

---

## 1. How Everything Fits Together (60-Second Mental Model)

ClawUpload never opens ngrok/Cloudflare tunnels and never stores secrets in Google Drive:

| Folder / File | What Lives Here | Shared With Colab? |
|---|---|---|
| `.env` | Global fallback keys (`OPENROUTER_API_KEY`, `CONTROL_API_BEARER_TOKEN`) | **Never** |
| `output/channels/<CHANNEL>/` | Isolated per-channel OAuth, YouTube token, OpenRouter key, `env.json` | **Never** |
| `output/studio_state.json` | UI Config toggles (`compute_hub.*`, `cinema.*`, schedules, voice) | **Never** |
| `compute_hub/` ↔ `MyDrive/ai-compute-hub/` | **Mailbox only**: `heartbeat.json`, `jobs/{pending,running,done,failed}/`, `inputs/` (staged WAV/PNG refs), `outputs/`, optional `STOP` | **Yes (via `rclone`, excluding `models/**`)** |

**Rule of precedence:** `Non-empty Env Var` → `StudioState (UI Config)` → `Built-in Default`.  
*(Leave `.env` lines commented out so the PWA **Config** screen controls them cleanly — including inside Docker.)*

---

## 2. Per-Task Boolean Routing (`Colab Hub` vs. `OpenRouter`)

In **More → Config → Compute Hub (Colab)**, flip each model call independently:

| Toggle | When ON (`true`) | When OFF (`false`) |
|---|---|---|
| `compute_hub.route.llm` | Try Colab (`qwen3:8b/14b` Ollama or `TPU v5e-1`) first | Budget OpenRouter default |
| `compute_hub.route.image` | Try Colab (`SDXL-Lightning` / `FLUX`) first | Budget OpenRouter image |
| `compute_hub.route.video` | Try Colab (`LTX-2B` / `Wan 14B`) first | Budget OpenRouter video |
| `compute_hub.route.voice` | Try Colab (`Qwen3-TTS` / `Kokoro` / `Zonos` / `XTTS`) first | `gTTS` CPU fallback |
| `compute_hub.route.transcribe` | Route Whisper jobs to Colab GPU | Skipped |
| `compute_hub.route.lipsync` | Route talking close-ups to Free `T4` `MuseTalk` (\$0, exact voice) | Auto-reroute to OpenRouter (`happywan` 480p / `gemini-omni-1.2-flash` 720p) within `max_movie_cost_usd` |

**Zero orphan jobs:** If Colab is offline (`heartbeat.json` missing or older than `180s`), ClawUpload **does not** drop junk files in `jobs/pending/` — it jumps straight to OpenRouter / `gTTS`. Only explicit `studio hub export` or `tpu_media_policy: "defer_to_t4"` queues while a GPU isn’t live.

---

## 3. Free Tier (`T4` / `TPU v5e-1`) vs. Paid Tier (`L4` / `A100`)

The Colab worker ([`notebooks/gpu_hub_worker.ipynb`](../notebooks/gpu_hub_worker.ipynb)) **auto-detects** its hardware and runs **stage-batched VRAM unloading** (LLM → unload → TTS → unload → Images → unload → Clips) so Free T4 (15 GB VRAM / 12.7 GiB RAM) doesn't OOM:

| Task | **Free `T4` (15 GB)** | **Free `TPU v5e-1` (16 GB HBM)** | **Pro `L4` (24 GB)** | **Pro/Ultra `A100` (40–80 GB)** |
|---|---|---|---|---|
| **LLM** | `qwen3:8b` (`Q4_K_M`) | `Qwen/Qwen3-8B` BF16 (`transformers` + `torch_tpu`) | `qwen3:14b` | `qwen3:14b` / `32b` |
| **Images** | `SDXL-Lightning` (fast) or `FLUX.1-schnell` Q4 | **Defer → `T4`** or OpenRouter | `FLUX.1-schnell` / `dev` FP8 | `FLUX.1-dev` FP16 + LoRA |
| **Video Clips** | `LTX-2B` (~5–15m/5s) or `Wan 1.3B` (~10–30m/5s); **off by default** | **Defer → `T4`** or OpenRouter | `Wan 2.1/2.2 14B` GGUF Q5/Q6 | `Wan 2.1/2.2 14B` FP8 720p |
| **Voice / Cloning** | **`Qwen3-TTS` (Apache-2.0)**, `Kokoro-82M` (Apache-2.0), optional `XTTS v2` (CPML non-commercial) | **Defer → `T4`** or `gTTS` | `Qwen3-TTS 1.7B` / `Zonos v0.1` | Same (fast batch) |
| **Whisper** | `faster-whisper small` INT8 | **Defer → `T4`** | `large-v3-turbo` | `large-v3` |

- **Monetization note:** Default voice cloning is **`Qwen3-TTS` (Apache 2.0)** because Coqui `XTTS v2` is **non-commercial (CPML)**.
- **Overnight movie math on Free T4:** All-video 11-min movies take 11–66+ hrs (exceeds free quotas). **Hybrid cinema** (~25–30% director-chosen hero clips + steady continuous plates + character dialogue) takes **~1.5–4 hrs** and resumes safely per shot from Drive!

---

## 4. Zero-Manual-Input Movie Continuity (`M8`)

Movies **never** apply forced Ken Burns zoom (`zoom_ratio = 0.0` by default). Camera motion (`push_in`, `pull_back`, `pan_left`, `pan_right`, or video clip) happens **only when the director/shot plan requests it**. *(Shorts and Long keep their existing `0.02` zoom untouched.)*

You do **not** need to upload voice recordings or hand-draw models:
- **Character Voice:** Describe `voice_profile` in text → **`Qwen3-TTS VoiceDesign`** generates one locked seed WAV (`universes/<id>/characters/voices/<char>.wav`).
- **Character Visuals:** `./run.sh universe character canon-pack <U> <CHAR>` (or Cinema UI **Canon pack**) generates `front`, `three_quarter`, and `full_body` reference plates.
- **Locations / Environments:** `./run.sh universe location add <U> <LOC>` + `plate` (or Cinema UI **Locations → Plate**) generates consistent establishing plates passed alongside character refs on every shot.

---

## 5. Local Testing Playbook (Zero Colab Credits Needed)

```bash
# Step A — Fix host folder ownership once if Docker created root-owned folders
sudo chown -R "$USER:$USER" compute_hub output/topics_processed_topicsdigest.csv

# Step B — Start Control API + PWA locally
source venv/bin/activate
PYTHONPATH=app python -m control_api.main

# Step C — Check Hub status & pretend a Colab hit (no Google account needed)
export COLAB_HUB_DIR=/tmp/test_hub
PYTHONPATH=app python -m cli.main hub export --task hello_gpu --job-id demo1 --prompt "test"
mkdir -p /tmp/test_hub/outputs/clawupload/demo1
echo '{"ok": true}' > /tmp/test_hub/outputs/clawupload/demo1/hello.json
PYTHONPATH=app python -m cli.main hub status
PYTHONPATH=app python -m cli.main hub ingest --job-id demo1 --dest /tmp/test_ingest

# Step D — Stop / resume / clean stale pending jobs
PYTHONPATH=app python -m cli.main hub stop
PYTHONPATH=app python -m cli.main hub resume
PYTHONPATH=app python -m cli.main hub clean --yes
```

---

## 6. Live Colab Activation (Human-Only Steps)

1. Confirm `MyDrive/ai-compute-hub/` exists on the same Google account as your Colab plan.
2. Install `rclone` and run `rclone config` once to authorize `gdrive:` (never commit `rclone.conf`).
3. Upload `notebooks/gpu_hub_worker.ipynb` to Colab (start on **Free `T4`** with `AUTO_UNASSIGN = False`).
4. Run Cells 1–4 and optionally run `bash scripts/rclone_hub_daemon.sh` locally (15s poll loop; stops on Ctrl-C or `hub stop`).
5. Copy verified ComfyUI API workflow JSONs from `config/colab_hub/workflows/` (after matching checkpoint filenames!) to `MyDrive/ai-compute-hub/workflows/`.
6. Flip `AUTO_UNASSIGN = True` once verified to stop billing/quota automatically when idle.

---

## 7. Troubleshooting

| Symptom | Fix |
|---|---|
| `PermissionError` or UI says folder read-only | Run `sudo chown -R "$USER:$USER" compute_hub` |
| `TPU` online and images aren't running | Normal — TPU runs `llm_batch` only. Set `tpu_media_policy` to `openrouter` (instant) or `defer_to_t4` (next Free T4 batch). |
| Runaway Colab loop | Run `./run.sh hub stop` (writes `STOP` sentinel) and sync with `rclone`. |
| UI Config toggle ignored | Check `.env` — non-empty `COLAB_HUB_*` vars override `StudioState`. |
| `dry_run` didn't stop Shorts upload | `runtime_overrides.dry_run` is **Movie / Control API only**. Use **Pause uploads** for Shorts & Long. |

---

## 8. End-to-End Run Tracing & Audit Logs (All 3 Verticals)

Every **Shorts**, **Long-form**, and **Movie** run automatically writes a secret-free JSONL trace to:
`output/traces/<pipeline>/<run_id>/events.jsonl`

- **Recorded events:** `run_start`/`run_end`, `route_decision` (exact reason e.g. `cache_hit`, `hub_offline`, `route_toggle_off`, `free_t4_clips_disabled`, `lipsync_failover_720p`), `model_io` (provider, model, prompt/response previews, latency ms, tokens, estimated USD), `frame_chain`, `lipsync`, and `spend_gate`.
- **Safety:** API keys, bearer tokens, and inline base64 data URLs are scrubbed automatically (`[REDACTED]`, `<base64:mime:size>`).
- **Inspect:** `./run.sh runs list`, `./run.sh runs trace --run-id <id>`, `GET /v1/runs/{run_id}/trace`, or click **Trace** in the **Home** / **Cinema** UI.
- **Retention & full prompts:** `CLAWUPLOAD_TRACE_RETENTION_DAYS` (default `30` days); opt into full prompt files via `CLAWUPLOAD_TRACE_FULL_PROMPTS=1`.
