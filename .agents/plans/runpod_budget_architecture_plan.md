# Implementation Plan: Ultra-Budget RunPod Architecture (`runpod-compute-plane`)

> **Backup complete:** All prior work (brand redesign, effective config sync, Dashboard stats fix, unified voice engine, live OpenRouter pricing, pre-populated form defaults, and retired-model upgrades) is safely committed and pushed to `origin/colab-compute-hub` at **`d4ff83e`**. This plan starts clean on branch **`runpod-compute-plane`**.

---

## Goal Description

Flagship OpenRouter video models now cost **\$62–\$120 per 11-minute all-video movie** (after `seedance-1-5-pro` retired Nov 2026), while Free Colab `T4` takes **22–66 hours** of disconnect-prone runtime for the same 132 clips.

This plan pivots ClawUpload's heavy compute plane to **Ephemeral RunPod Batch Pods** (keeping Free Colab `T4` as an optional \$0 tier and OpenRouter strictly for cheap/free LLMs and optional failover), cutting an **11-minute all-video movie** to **~\$2–\$6** in **~1–3 hours**, with **\$0.00/mo idle compute AND \$0.00/mo idle storage**.

### Why Ephemeral Batch Pods Beat Every Other RunPod Option on a Low Budget

| Option | Idle Compute | Idle Storage | Cold Start / Overhead | 11-Min Movie (132 × 5s) | Verdict |
| --- | --- | --- | --- | --- | --- |
| **OpenRouter API** | \$0 | \$0 | Instant | **\$62 – \$120** | Too expensive for full movies |
| **Free Colab `T4`** | \$0 | \$0 | Frequent disconnects | **22–66 hrs** *(not viable)* | Great for stills / voices / LLM only |
| **RunPod Serverless (Flex)** | \$0 | \$7–\$9/mo (Vol) | Higher GPU rate + 30–90s cold start billed per burst | **~\$6 – \$10+** *(higher unit rate + bursts)* | Best only for rare 1-clip API pings |
| **RunPod Pod + Network Volume** | \$0 *(if terminated)* | **\$7–\$9/mo** (100 GB, DC-locked!) | ~30s boot | **\$2 – \$6** + \$7–\$9/mo fixed | Worth it **only** at 20–30+ boots/month |
| **RunPod Ephemeral Pod + R2** *(Recommended)* | **\$0** *(auto-terminated)* | **\$0/mo** *(R2 10 GB free)* | ~2–3 min HF weight pull (**~\$0.05–\$0.18/boot!**) | **\$2 – \$6 total** *(zero fixed monthly fee!)* | **Best low-budget option — zero DC lock-in!** |

> **The math that saves \$84–\$108/year:**
> Pulling ~30 GB of FP8 weights (`Wan 2.2` LightX2V + `Qwen3-TTS` + `MuseTalk` + `FLUX Q4`) over RunPod's datacenter link takes ~2–3 minutes (~**\$0.05** on `L40S`, ~**\$0.18** on `H100`). A 100 GB Network Volume costs **\$7–\$9/month** 24/7 — equal to **~140 `L40S` boots** or **~40 `H100` boots** per month — AND locks you to one datacenter (often out of `H100`/`L40S` stock). Ephemeral Pods + Cloudflare R2 (10 GB free, \$0 egress) cost **\$0.00/mo** when idle and can grab the cheapest available GPU in **any** datacenter.

---

## Critical RunPod Billing Rules (Built Into Code, Never Left to Memory)

> [!CAUTION]
> **4 silent wallet killers this architecture eliminates automatically:**
> 1. **`STOP` ≠ `TERMINATE`:** Stopping a Pod leaves its **Volume Disk billed at DOUBLE rate (\$0.20/GB/mo vs. \$0.10/GB/mo)**. Our worker and watchdog always call **`DELETE /v2/pods/{pod_id}` (Terminate)** — never `stop` — putting all model weights on **Container Disk** (\$0 when terminated).
> 2. **RunPod REST v1 & GraphQL are retired:** All automation targets **RunPod REST API v2** (`https://api.runpod.io/v2`) with `Authorization: Bearer <RUNPOD_API_KEY>`.
> 3. **Never wake the GPU for scripts or waiting:** LLMs (`nemotron:free` / `gemini-3.1-flash-lite` ~\$0.01), casting chat, topic curation, and human script approvals **finish before** a Pod is ever booted.
> 4. **Batch multiple jobs into one boot:** You pay the ~2-minute model download **once** whether you render 1 pilot or 2 movies + 10 Shorts together.

---

## Target Architecture

```mermaid
flowchart LR
    subgraph Studio["ClawUpload VPS / Laptop ($0 idle)"]
        UI["PWA UI + CLI<br/>(Queue · Cost Gate · STOP NOW)"]
        LLM["Scripts / Beats / Casting<br/>(OpenRouter Free / ~$0.01)"]
        WD["External Watchdog<br/>(REST v2 TTL + Orphan Killer)"]
        DB["output/ & clawupload_studio.db"]
    end

    subgraph R2["Cloudflare R2 Mailbox (10 GB Free · $0 Egress)"]
        Q["jobs/pending/ · running/ · done/"]
        IN["inputs/ (speaker_wav, canon refs)"]
        OUT["outputs/ (every clip uploaded immediately!)"]
        HB["heartbeat.json ($ burned, ETA, stage)"]
    end

    subgraph Pod["Ephemeral RunPod Pod (OFF 99% of month)"]
        D["Stage-Batched Worker<br/>1. Stills (FLUX/SDXL)<br/>2. Voice (Qwen3-TTS)<br/>3. Clips (Wan 2.2 4-step LightX2V)<br/>4. Lip-Sync (MuseTalk)<br/>5. QC (Whisper)"]
        DM["In-Pod Dead-Man Switch<br/>Auto-DELETE /v2/pods/{id}"]
    end

    LLM --> Q
    UI -->|"Pre-flight cap gate<br/>POST /v2/pods (REST v2)"| Pod
    UI -.->|"Big Red STOP NOW"| WD
    WD -->|"Force DELETE if TTL/cap hit"| Pod
    Q <--> D
    IN --> D
    D -->|"Per-clip Spot-safe upload"| OUT
    D --> HB
    OUT --> DB
    D -->|"Queue empty / idle / max $"| DM
    DM -.->|"Self-terminate"| Pod
```

### Three-Layer "Impossible to Drain My Credit" Guardrail
1. **Pre-flight Cost Gate (`Control API`):** Blocks `POST /v2/pods` unless `estimated_usd <= runpod.max_session_usd` (default **\$5.00**). Displays live hourly rate + estimated time + Spot vs. On-Demand toggle.
2. **In-Pod Dead-Man Switch (`worker/runpod_worker.py`):** Calls `DELETE /v2/pods/{pod_id}` on itself when **any** trigger fires:
   - Pending queue is empty for `idle_timeout_sec` (default **`120s`**)
   - Wall-clock runtime hits `max_session_minutes` (default **`90m`**)
   - Estimated spend hits `max_session_usd` (default **`$5.00`**)
   - Fatal boot/CUDA error occurs after retries
3. **External Control-API Watchdog (`app/services/runpod/watchdog.py`):** Polls `GET /v2/pods` every 60s while any `clawupload-*` pod is tracked, updates live `$ burned` in the UI topbar, and **force-terminates** orphaned pods even if the worker crashed or lost network.

### Spot-Safe Per-Clip Checkpointing
Every clip, still, and WAV uploads to **R2 `outputs/`** the instant it finishes (and writes `done/<job_id>.json`). If a **Spot `L40S` (\$0.79/hr)** or **Spot `H100` (\$1.99/hr)** gets preempted at clip #80 of 132:
- Zero completed clips are lost.
- Clicking **Resume Batch** (or auto-relaunch if enabled within cap) boots a fresh Spot pod that **skips clips 1–80** and finishes **81–132**.

---

## Monthly Budget Reality (What You Actually Spend)

| Budget Mode | Monthly Spend | What You Can Produce |
| --- | --- | --- |
| **Free Mode** *(Free Colab `T4`)* | **\$0 / mo** | Unlimited stills-only Shorts/Long + 90s hybrid pilots (manual Colab sessions). |
| **Starter Batch** *(RunPod Ephemeral Spot)* | **\$5 – \$10 / mo** | **1–2 full 11-min all-video movies** *or* **8–15 × 90s pilots** + daily Shorts/Long stills/TTS! |
| **Creator Batch** *(RunPod Ephemeral `L40S`/`H100`)* | **\$20 – \$30 / mo** | **5–10 full 11-min all-video movies/mo** (same output on OpenRouter = **\$310 – \$1,200/mo**!). |

### Hardware Selection Priority (Auto-Picked by Stock + Budget)
1. **Default Best Balance (`L40S` 48 GB):** `Spot ~$0.79/hr` / `On-Demand ~$1.09–$1.40/hr` — holds FP8 `Wan 2.2` comfortably (~45–90s/clip → **~2.5–3 hrs / \$2.00–\$4.20 per 11-min movie**).
2. **Fastest (`H100` 80 GB):** `Spot ~$1.99–$2.69/hr` / `On-Demand ~$3.51–$4.76/hr` — zero offloading (~15–35s/clip → **~1.2 hrs / \$2.40–\$5.70 per 11-min movie**).
3. **Draft / Tightest Budget (`RTX 4090` 24 GB):** `Spot ~$0.34/hr` / `On-Demand ~$0.60–$0.89/hr` — 480p/640p drafts (~4.5–5 hrs / **\$1.70–\$4.45 per 11-min movie**).

---

## User Review Required

> [!IMPORTANT]
> **Per-channel secrets (matching YouTube & OpenRouter) — fallback to `.env`:**
> Just like YouTube OAuth and `openrouter.key`, **RunPod** and **Cloudflare R2** secrets live per channel inside **`output/channels/<CHANNEL>/`** (with automatic fallback to global `.env` if a channel has none configured — zero cross-channel clobbering!):
> 1. **`RUNPOD_API_KEY`** — per-channel `output/channels/<CHANNEL>/runpod_r2.json` (`0600`) → channel `env.json` → global `.env`.
> 2. **Cloudflare R2 (`R2_ENDPOINT`, `R2_BUCKET`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`)** — per-field precedence: channel `runpod_r2.json` (`0600`) → channel `env.json` → global `.env`. Free 10 GB tier (\$0 egress!).
> 3. **Docker image** — we provide `docker/runpod_worker/Dockerfile` + pre-built `bootstrap.sh` (optional Docker Hub / GHCR push for fastest boots, or RunPod's standard PyTorch image + bootstrap script).
>
> All API responses stay **redacted** (only `*_present`, `source: "channel" | "env" | "unset"`, non-secret bucket name & endpoint host). Never committed, never placed in R2 job manifests!

> [!WARNING]
> **Optional self-terminate secret scoping:**
> To let the in-pod Dead-Man Switch call `DELETE /v2/pods/{id}` even if your VPS is turned off, the pod receives its own `RUNPOD_API_KEY` + `RUNPOD_POD_ID` strictly via RunPod Pod environment variables (encrypted in transit via REST API v2, **never** written to R2 manifests or logs). Rotate/revoke the key anytime in RunPod settings.

> [!NOTE]
> **Governance & Zero-Touch check:**
> This keeps `colab-compute-hub` (`d4ff83e`) 100% intact as a working backup and optional \$0 tier. Shorts/Long remain deterministic pipelines; LangGraph crew stays Cinema-only.

---

## Open Questions

> [!IMPORTANT]
> Please confirm these 4 choices before I start implementing on `runpod-compute-plane`:
> 1. **Storage mode default:**
>    - **(a) Recommended: Ephemeral Container Disk + Cloudflare R2 (10 GB free, \$0/mo idle)** — cheapest unless you run 20+ boots/month.
>    - **(b) Optional Network Volume (100 GB, ~\$7–\$9/mo fixed)** — faster 30s boots, locked to one DC. *(Plan supports both via a single `runpod.storage_mode` toggle!)*
> 2. **Default GPU preference:**
>    - **(a) Recommended: `auto_value` (`L40S` Spot → `L40S` On-Demand → `H100` Spot → `RTX 4090` Spot)** — best speed-per-dollar & always finds stock.
>    - **(b) `fastest` (`H100` 80 GB first)** — ~1 hr per 11-min movie.
>    - **(c) `cheapest` (`RTX 4090` Spot first)** — lowest hourly rate (slower 480p).
> 3. **Spot auto-resume behavior when preempted:**
>    - **(a) Recommended: Notify + manual 1-click Resume** (zero surprise spend if Spot rates spike).
>    - **(b) Auto-relaunch up to 2 times** within `max_session_usd`.
> 4. **Keep Free Colab `T4` Hub selectable as Tier 0 (`colab_hub`)?**
>    - **(a) Recommended: Yes** — selectable `compute.provider`: `runpod` | `colab_hub` | `openrouter` (so you can still use Free `T4` for \$0 stills/voices anytime!).

---

## Proposed Changes

Ordered bottom-up (`config` / `core` → `services` → `worker` → `cli` / `control_api` → `client/` → `harness/docs`).

### 1. Configuration & State (`core/` + `config/runpod/`)

#### [NEW] `config/runpod/profiles.yaml`
Non-secret hardware, pricing baseline, and fast-workflow specs for `rtx_4090`, `l40s`, `a100_80gb`, and `h100_80gb`:
- Exact RunPod REST v2 GPU IDs, VRAM GB, fallback Spot/On-Demand hourly rates, recommended resolution, estimated seconds per 5s clip, and stage memory settings (`Wan 2.2 LightX2V` 4-step FP8, `FLUX.1-schnell` Q4/FP8, `Qwen3-TTS` 0.6B/1.7B, `MuseTalk`, `faster-whisper`).
- Storage modes (`ephemeral` vs `network_volume`) and HuggingFace cache manifest (exact model repos + SHA/file sizes, keeping total Container Disk lean: ~60–80 GB during active run, **\$0** after terminate).

#### [MODIFY] [state.py](file:///home/sarakb/projects/clawupload/app/core/state.py)
- Add `DEFAULT_STATE["compute_provider"] = "runpod"` (supports `"runpod" | "colab_hub" | "openrouter"`).
- Add `DEFAULT_STATE["runpod"]`:
  ```python
  "runpod": {
      "enabled": True,
      "storage_mode": "ephemeral",          # ephemeral ($0 idle) | network_volume
      "network_volume_id": "",
      "gpu_preference": "auto_value",       # auto_value | fastest | cheapest
      "prefer_spot": True,
      "auto_resume_spot": False,            # per Open Question #3
      "max_session_usd": 5.0,               # hard pre-flight + in-pod cap
      "max_session_minutes": 90,
      "idle_timeout_sec": 120,
      "container_disk_gb": 80,
      "video_workflow": "wan_2_2_lightx2v_4step",
      "r2_sync_dir": "compute_hub",         # local mirror/staging folder
      "auto_terminate_on_drain": True,
  },
  ```

---

### 1b. Per-Channel RunPod & R2 Credentials (`app/services/storage/channel_credentials.py`)

Reuses the **exact same** `output/channels/<CHANNEL>/` store used by YouTube OAuth and OpenRouter — no new secret store!

#### [MODIFY] [channel_credentials.py](file:///home/sarakb/projects/clawupload/app/services/storage/channel_credentials.py)
- Store optional per-channel RunPod & R2 credentials in `output/channels/<CHANNEL>/runpod_r2.json` (written atomically with `0o600` permissions; never echoed back raw).
- Add helpers following the exact `resolve_openrouter_key(channel)` pattern:
  - `put_runpod_key(channel, api_key)` / `delete_runpod_key(channel)`
  - `put_r2_credentials(channel, *, endpoint, bucket, access_key_id, secret_access_key)` / `delete_r2_credentials(channel)`
  - `resolve_runpod_api_key(channel) -> str` *(channel `runpod_r2.json` → channel `env.json` → global `.env` `RUNPOD_API_KEY`)*
  - `resolve_r2_config(channel) -> dict[str, str]` *(per-field precedence: channel `runpod_r2.json` → channel `env.json` → global `.env`)*
- Track `_base_runpod` and `_base_r2` inside `_sync_base_env()` / `clear_applied_channel_env()` / `apply_channel_credentials(channel)` / `build_channel_process_env(channel)` so switching channels **never** leaks another channel's RunPod or R2 credentials.
- Extend `redacted_status(channel)` with non-secret provenance only:
  - `runpod_present`, `runpod_source` (`"channel" | "env" | "unset"`)
  - `r2_configured`, `r2_source` (`"channel" | "env" | "unset"`), `r2_bucket` (non-secret), `r2_endpoint_host` (non-secret)
- Add `channel` to `output/runpod_sessions.json` records so spend history tracks dollars burned per channel profile.

#### [MODIFY] [control_api/main.py](file:///home/sarakb/projects/clawupload/app/control_api/main.py) (channel credential routes)
- `PUT /v1/channels/{channel}/runpod` *(save per-channel `RUNPOD_API_KEY`)*
- `DELETE /v1/channels/{channel}/runpod` *(clear override; reverts to global `.env` fallback)*
- `PUT /v1/channels/{channel}/r2` *(save per-channel `R2_ENDPOINT`, `R2_BUCKET`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`)*
- `DELETE /v1/channels/{channel}/r2` *(clear override; reverts to global `.env` fallback)*

#### [MODIFY] [YoutubeConnectPanel.tsx](file:///home/sarakb/projects/clawupload/client/src/components/YoutubeConnectPanel.tsx) (or companion `RunPodSecretsCard.tsx` inside `SecretsScreen.tsx`)
- Right below each channel's **OpenRouter API Key** card, add a **RunPod & Cloudflare R2** card matching the exact same UI pattern:
  - Status badges: `RunPod: Channel / .env / Unset` and `R2: Channel / .env / Unset (bucket name)`
  - Password inputs (write-only, never echoes saved keys), **Save** button, and **Use .env Default (Clear override)** button.

---

### 2. RunPod REST API v2 Client, R2 Mailbox & Watchdog (`app/services/runpod/`)

#### [NEW] `app/services/runpod/__init__.py`
Clean package boundary.

#### [NEW] `app/services/runpod/api_client.py`
Strict **RunPod REST API v2** client (`https://api.runpod.io/v2`) — **zero v1 / GraphQL calls**:
- `list_pods()` → `GET /v2/pods`
- `get_pod(pod_id)` → `GET /v2/pods/{pod_id}`
- `create_ephemeral_pod(spec)` → `POST /v2/pods` (always `volumeInGb=0` for `ephemeral` mode to block the `$0.20/GB/mo` stopped volume trap! Optional `networkVolumeId` when `storage_mode == "network_volume"`.)
- `terminate_pod(pod_id)` → `DELETE /v2/pods/{pod_id}` (idempotent; handles 404 as already terminated!)
- `list_gpu_availability()` → best-effort live Spot/On-Demand pricing + stock lookup, falling back to `config/runpod/profiles.yaml`.
- Hard invariant check: raises `ValueError` if caller requests `stop` instead of `terminate` on an ephemeral pod or attempts to put `OPENROUTER_API_KEY` / YouTube OAuth tokens into Pod env!

#### [NEW] `app/services/runpod/r2_mailbox.py`
Zero-egress **S3/Cloudflare R2** transport implementing the exact same atomic layout as [models.py](file:///home/sarakb/projects/clawupload/app/services/compute_hub/models.py) (`jobs/pending/`, `jobs/running/`, `jobs/done/`, `jobs/failed/`, `inputs/`, `outputs/`, `heartbeat.json`):
- Reuses `HubJob`, `HubResult`, `HubHeartbeat`, and the existing `SecretInManifestError` check (forbids secret keys in manifests!).
- Supports `boto3` S3/R2 when `R2_ENDPOINT` + keys are configured, or local directory mirror for tests & offline inspection (`LocalMailbox` double without mocking internal layers).
- **Content-addressed output caching:** skips uploading/re-rendering any `job_id` whose `outputs/<project>/<job_id>/` + `done/<job_id>.json` already exists (powering instant **Spot preemption resume**!).

#### [NEW] `app/services/runpod/batch_planner.py`
Stage-ordered batch compiler + RunPod cost/time estimator:
- Groups pending jobs into **strict VRAM-friendly stages** (`comfy_still` → `tts_batch` / `tts_voice_design` → `comfy_clip` → `musetalk_lipsync` → `whisper_transcribe`) so each model loads **once** and unloads cleanly before the next stage!
- Estimates:
  - Weight download overhead (`~2.5 min` if `ephemeral`, `~0.5 min` if `network_volume`)
  - Per-stage render minutes on each GPU (`rtx_4090`, `l40s`, `h100_80gb`)
  - Total USD (`Spot` & `On-Demand`) vs. **equivalent OpenRouter USD** (showing exact **savings %**!)
- Enforces `estimated_usd <= runpod.max_session_usd` before launching.

#### [NEW] `app/services/runpod/watchdog.py`
External wallet-protection daemon & Pod lifecycle controller:
- Tracks active Pod records atomically in `output/runpod_sessions.json` (pod ID, GPU, hourly rate, started_at, max_session_usd, max_session_minutes, status, final estimated USD).
- `launch_batch_session(...)` — validates cost gate, picks best available GPU per `gpu_preference`, creates Pod via `api_client.create_ephemeral_pod(...)`, records session.
- `check_and_enforce()` — polls active Pods; calls `DELETE /v2/pods/{id}` immediately if TTL elapsed, spend cap hit, queue drained past `idle_timeout_sec`, or user pressed **STOP NOW**.
- `emergency_stop_all()` — terminates every tracked `clawupload-*` Pod immediately and logs the exact run duration & estimated spend.

---

### 3. Ephemeral RunPod Worker & One-Click Container (`docker/runpod_worker/`)

#### [NEW] `docker/runpod_worker/Dockerfile`
Lean CUDA 12.x image pre-installing Python deps (`torch`, `boto3`, `huggingface_hub`, `comfyui` + `SageAttention`, `qwen-tts`, `musetalk`, `faster-whisper`) with **zero baked model weights** (so the image stays small & pulls fast!).

#### [NEW] `docker/runpod_worker/bootstrap.sh`
Fast startup script (also runnable on RunPod's default PyTorch template):
- Uses `/tmp/models` (Container Disk — **\$0 when terminated**) or `/runpod-volume/models` (when `storage_mode=network_volume`).
- Downloads **only** the model weights required for the stages present in `jobs/pending/` (e.g., skips `Wan 2.2` download completely if the batch only has stills & voices — saves minutes!).
- Enables `HF_HUB_ENABLE_HF_TRANSFER=1` for max datacenter download speed (~5–10 Gbps).
- Sets `trap cleanup EXIT` to attempt self-termination via `DELETE /v2/pods/${RUNPOD_POD_ID}` even on crashes!

#### [NEW] `docker/runpod_worker/runpod_worker.py`
Stage-batched mailbox consumer with built-in Dead-Man Switch:
1. Reads all `jobs/pending/*.json` from R2 (sorted by stage: `still` → `voice` → `clip` → `lipsync` → `whisper`).
2. Writes `heartbeat.json` every 15s (`gpu`, `stage`, `completed`, `total`, `elapsed_sec`, `estimated_usd`, `eta_sec`).
3. Loads **one** model family per stage, processes ALL jobs in that stage, uploads each output file + `done/<job_id>.json` **immediately** to R2 (Spot-safe!), then unloads & calls `torch.cuda.empty_cache()` before the next stage.
4. Supports **`Wan 2.2` FP8 + 4-step LightX2V / Lightning LoRA** + **first-frame I2V chaining** (`frame_images[first_frame]`) + `SageAttention` for ~15–35s (`H100`) / ~45–90s (`L40S`) per 5s clip!
5. Runs Dead-Man Switch check after every job & every 15s idle poll: calls `DELETE /v2/pods/${RUNPOD_POD_ID}` when queue empty for `idle_timeout_sec`, `max_session_minutes` hit, or `estimated_usd >= max_session_usd`.

#### [NEW] `config/runpod/workflows/wan_2_2_lightx2v_4step.json`
Exported ComfyUI API workflow template for fast 4-step `Wan 2.2` FP8 I2V/T2V with `SageAttention` + `{{PROMPT}}` / `{{FIRST_FRAME}}` / `{{WIDTH}}` / `{{HEIGHT}}` / `{{FRAMES}}` placeholders.

---

### 4. Integration With Existing Pipelines, Pricing, CLI & Control API

#### [MODIFY] [compute_hub/client.py](file:///home/sarakb/projects/clawupload/app/services/compute_hub/client.py) & [effective_config.py](file:///home/sarakb/projects/clawupload/app/services/control_plane/effective_config.py)
- Add `compute_provider` selector (`runpod` | `colab_hub` | `openrouter`) and `runpod.*` keys to `CONFIG_ALLOWLIST`, `GLOBAL_CONFIG_KEYS`, and `ENV_OVERRIDE_MAP` (`RUNPOD_STORAGE_MODE`, `RUNPOD_GPU_PREFERENCE`, `RUNPOD_MAX_SESSION_USD`, `RUNPOD_PREFER_SPOT`, etc.).
- Keep `enqueue_if_offline=False` default for live sync runs; add **Batch Queue Mode** (`enqueue_batch_job(...)`) when `compute_provider == "runpod"` so Shorts, Long, and Cinema movies queue all stills/voices/clips/lip-sync into R2 before booting a single GPU!
- Update `vertical_cost_estimator.py` to add a **`RunPod Batch Estimate`** comparison right beside OpenRouter USD (`$3.10 on RunPod L40S Spot vs. $99.57 on OpenRouter — save 97%!`).

#### [MODIFY] [cli/main.py](file:///home/sarakb/projects/clawupload/app/cli/main.py)
Add `./run.sh runpod` command group:
- `runpod status` — live pod state, pending R2 queue counts, `$ burned`, orphan check.
- `runpod plan` — preview stage-batched plan + Spot/On-Demand cost across `4090` / `L40S` / `H100` vs. OpenRouter.
- `runpod launch [--gpu l40s|h100|4090] [--spot/--on-demand] [--max-usd 5.0]` — pre-flight gate + `POST /v2/pods`.
- `runpod sync` — pull finished outputs from R2 into `universes/` & `output/`.
- `runpod stop` — **emergency terminate all `clawupload-*` pods (`DELETE /v2/pods/{id}`)**.

#### [MODIFY] [control_api/main.py](file:///home/sarakb/projects/clawupload/app/control_api/main.py)
Start `watchdog` background poll loop (lightweight, zero cost when no pod active) and add bearer-protected routes:
- `GET /v1/runpod/status`
- `GET /v1/runpod/plan`
- `POST /v1/runpod/launch` *(enforces `max_session_usd` cap!)*
- `POST /v1/runpod/stop` *(emergency terminate all!)*
- `POST /v1/runpod/sync`
- `GET /v1/runpod/history` *(session ledger: GPU, duration, clips completed, total USD burned)*

---

### 5. Frontend (`client/` PWA) — Live Cost Guardrail UI

All components strictly use `client/src/styles/tokens.css` tokens (zero raw hex/rgb, zero inline `style={{}}`, `tabular-nums` for spend/timers).

#### [MODIFY] [AppShell.tsx](file:///home/sarakb/projects/clawupload/client/src/components/AppShell.tsx)
- Add a **live topbar status pill**:
  - When idle: `GPU: OFF ($0/hr)` (muted cream badge)
  - When active: **`● L40S · 14m · $0.19 · [STOP]`** (vermilion signal button — 1 click emergency terminate from ANY page!)

#### [NEW] `client/src/components/RunPodBatchPanel.tsx` (embedded in `HealthScreen.tsx` & linked from `CinemaScreen.tsx`)
- Shows **Pending R2 Queue** broken down by stage (`Stills`, `Voice`, `Video Clips`, `Lip-Sync`).
- GPU selector (`Auto Value`, `H100 Fastest`, `L40S Balanced`, `RTX 4090 Draft`) + `Spot / On-Demand` toggle + **Estimated RunPod Cost vs. OpenRouter Savings** comparison.
- **Launch Batch Pod** button (disabled if over `max_session_usd` or missing `RUNPOD_API_KEY` / R2 config) + **Emergency STOP NOW** button (calls `POST /v1/runpod/stop`).
- **Pre-flight Money-Safety Checklist** (ephemeral storage = \$0 idle, auto-terminate enabled, cap set) + **Session Spend History** table.

#### [MODIFY] [CostBreakdownCard.tsx](file:///home/sarakb/projects/clawupload/client/src/components/CostBreakdownCard.tsx) & [ConfigScreen.tsx](file:///home/sarakb/projects/clawupload/client/src/screens/ConfigScreen.tsx)
- `CostBreakdownCard`: add a compact comparison line: *"RunPod Batch Est.: ~\$X.XX (`L40S` Spot) — save Y% vs. OpenRouter"*.
- `ConfigScreen`: add **RunPod (Batch GPU)** settings group (`compute_provider`, `storage_mode`, `gpu_preference`, `prefer_spot`, `auto_resume_spot`, `max_session_usd`, `max_session_minutes`, `idle_timeout_sec`, `container_disk_gb`).

---

### 6. Docs, Operator Checklist & Harness Sensor

#### [NEW] `docs/RUNPOD_SETUP_AND_SAVINGS.md`
Exact step-by-step setup guide + **1-page Wallet-Safety Checklist**:
- Creating Cloudflare R2 free bucket (10 GB, \$0 egress) + scoped token.
- Creating RunPod API key + setting spend alerts in RunPod Billing dashboard.
- First 90s pilot test (~\$0.30) before running any 11-min movie.
- Exact `docker` / `bootstrap.sh` setup & monthly cost-control routine.

#### [NEW] `harness/sensors/runpod_safety_fitness.py`
Automated fitness gate wired into `harness/verify.sh` verifying:
- `api_client.py` uses **REST v2** (`api.runpod.io/v2`), never retired v1 (`rest.runpod.io/v1`) or GraphQL.
- Ephemeral mode enforces **`volumeInGb == 0`** (blocks the \$0.20/GB/mo stopped-volume trap).
- Default `max_session_usd <= 10.0`, `idle_timeout_sec <= 300`, `auto_terminate_on_drain is True`.
- Secret scrubbing forbids `OPENROUTER_API_KEY` / OAuth tokens in R2 manifests or Pod env.

---

## Verification Plan

### Automated Tests (TDD — written before implementation)
1. **[NEW] `tests/test_runpod/test_api_client.py`**: mocks `api.runpod.io/v2`; asserts REST v2 paths, `volumeInGb=0` on ephemeral pods, idempotent `DELETE` terminate (including 404), refusal to inject forbidden secrets, and GPU preference fallback order.
2. **[NEW] `tests/test_runpod/test_r2_mailbox.py`**: tests `HubJob` / `HubResult` round-trip, secret-in-manifest rejection, and Spot preemption resume (existing `done/<job_id>.json` + output skips re-render).
3. **[NEW] `tests/test_runpod/test_batch_planner.py`**: verifies strict stage ordering (`still` → `voice` → `clip` → `lipsync` → `whisper`), cost/time math across `4090`/`L40S`/`H100`, weight-download overhead (`ephemeral` vs `network_volume`), and hard `max_session_usd` pre-flight blocking.
4. **[NEW] `tests/test_runpod/test_watchdog.py`**: tests TTL expiry, spend-cap breach, empty-queue auto-terminate, `emergency_stop_all()`, and atomic `output/runpod_sessions.json` persistence.
5. **[NEW] `tests/test_runpod/test_worker_deadman.py`**: tests in-pod `runpod_worker.py` self-terminate triggers (`idle_timeout_sec`, `max_session_minutes`, `max_session_usd`) and immediate per-clip R2 upload order.
6. **[NEW] `tests/test_control_api/test_runpod_routes.py`**: tests auth (401 without bearer), `/v1/runpod/status`, `/plan`, `/launch` cap rejection (400), `/stop`, and `/history`.
7. **[NEW] `tests/test_storage/test_channel_runpod_r2_credentials.py`**: tests per-channel `runpod_r2.json` isolation (`0600` perms), fallback to global `.env` when unset, clear-override reverting to `.env`, zero cross-channel clobbering in `apply_channel_credentials` / `build_channel_process_env`, and redacted API responses (never leaking raw secrets).
8. **Full gate & build**:
   ```bash
   bash harness/verify.sh
   npm --prefix client run build
   ```
   (Including the new `runpod_safety_fitness.py` sensor!)

### Manual Live Smoke Test (~ \$0.30 Total Cost!)
1. Set up free Cloudflare R2 bucket + `RUNPOD_API_KEY` in `.env` (and set a **\$5 hard billing alert** in RunPod console).
2. Run `./run.sh runpod plan` and verify pending queue stages & cost estimate.
3. Launch **one tiny 2-still + 1-voice + 1×5s clip smoke batch** with `--max-usd 1.00`:
   - Confirm topbar pill shows live GPU, timer, and `$ burned`.
   - Confirm outputs appear in R2 & local `output/`.
   - Confirm the Pod **auto-terminates** itself within `120s` of finishing (double-check RunPod dashboard shows **0 running Pods AND 0 Volume Disks**!).
4. Run one **90s Cinema Pilot** (~\$0.30–\$0.60) before ever launching an 11-min movie.
