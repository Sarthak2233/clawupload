# Plan 1 of 2: Colab Compute Hub Infrastructure & Per-Task Routing (`colab-compute-hub`)

> **Status:** Split Draft for Approval — **Infrastructure only** (movie creative realism, no-forced-zoom, auto-generated character/environment/voice canon live cleanly in **[Plan 2](file:///home/sarakb/.gemini/antigravity/brain/1a5fcfb2-803b-46a8-94b5-6f541a0df9d4/plan2_movie_continuity_characters_and_voice_m8.md)**).  
> **Branch:** `colab-compute-hub` (uncommitted work on top of `d63ce67`).  
> **Risk Tier:** `moderate` — zero-touch preserved on Shorts/Long pipeline control flow.

---

## Goal Description

Fix the 4 real audit bugs and ship a **reliable, budget-aware, zero-tunnel Colab Compute Hub** with **simple boolean per-task routing** (Colab Hub vs. OpenRouter) across **Free (`T4` / `TPU v5e-1`)** and **Paid (`L4` / `A100`)** runtimes:

1. **Simple boolean routing per model call** — from the PWA **Config** screen or `.env`, flip each task independently between **Colab Hub** (`true`) and **OpenRouter / direct fallback** (`false`):
   - `compute_hub.route.llm`
   - `compute_hub.route.image`
   - `compute_hub.route.video`
   - `compute_hub.route.voice`
   *(Plus `compute_hub.route.transcribe` optional — defaults to `true`.)*
2. **Honoring your `"t4"` routing choice for `TPU v5e-1`:**
   - `TPU v5e-1` (16 GiB HBM, BF16) **cannot** run CUDA ComfyUI, Ollama, or XTTS — it advertises `capabilities: ["llm_batch", "hello_gpu", "python_script"]` **only**.
   - Add **`compute_hub.tpu_media_policy`**:
     - `"defer_to_t4"` *(queues `comfy_still`, `comfy_clip`, `tts_batch`, `whisper_transcribe` into `jobs/pending/` untouched by TPU so your next **Free `T4`** batch session processes them — **zero OpenRouter spend!** — while returning `deferred_t4` in batch mode or falling back only if the caller requires immediate completion)*
     - `"openrouter"` *(skips straight to cheap high-performing OpenRouter / `gTTS` without waiting for a T4 session)*
3. **Cheapest high-performing OpenRouter failover:**
   - When a route toggle is `false` **or** Colab is offline/fails/times out, use the **budget-tier OpenRouter defaults** in [model_capabilities.yaml](file:///home/sarakb/projects/clawupload/app/configs/model_capabilities.yaml) (overridable via `StudioState` / env vars — never hardcoded lock-in), paired with strong harness prompts and reference images.
4. **Fix all 4 audit bugs:**
   - **No orphan pending jobs** on offline failover (`enqueue_if_offline: bool = False` default; only explicit `studio hub export` or `tpu_media_policy="defer_to_t4"` queues while a GPU isn't attached).
   - **Real config precedence:** Non-empty Env Var → `StudioState` (`output/studio_state.json`) → default (fixing `docker-compose.yml` `${VAR:-}` so Docker never shadows UI toggles).
   - **All generators hooked + no dead probes:** Hook `generate_images()` (Shorts) & `generate_scene_images()` (Long), stage asset files under `compute_hub/inputs/<job_id>/`, add `llm_hook.py`, include `speaker_wav` hash + `language` in voice cache keys, and stop `generate_all_scene_voices()` from probing dead local XTTS when `skip_local_ai` is on.
   - **Real 8-handler [gpu_hub_worker.ipynb](file:///home/sarakb/projects/clawupload/notebooks/gpu_hub_worker.ipynb):** zero `NotImplementedError`, auto-detects `free_t4` / `free_tpu_v5e1` / `pro_l4` / `pro_a100`, **stage-batched VRAM unloading** (prevents free-T4 OOMs), 30s background heartbeat thread, and `STOP` sentinel.
5. **Governance, Harness Sensor, Docs & SVGs:**
   - New `harness/sensors/compute_hub_fitness.py` wired into [verify.sh](file:///home/sarakb/projects/clawupload/harness/verify.sh).
   - Plain-English [COMPUTE_HUB_GUIDE.md](file:///home/sarakb/projects/clawupload/docs/COMPUTE_HUB_GUIDE.md), updated [AGENTS.md](file:///home/sarakb/projects/clawupload/AGENTS.md), [phases.json](file:///home/sarakb/projects/clawupload/harness/state/phases.json), [CAPABILITY_PAIRING.md](file:///home/sarakb/projects/clawupload/harness/state/CAPABILITY_PAIRING.md), [OPERATIONS_MANUAL.md](file:///home/sarakb/projects/clawupload/docs/OPERATIONS_MANUAL.md) §16, `README.md`, and regenerated SVGs via [sync_diagrams.py](file:///home/sarakb/projects/clawupload/scripts/sync_diagrams.py).

---

## Verified Compute & Model Matrix (Free vs. Paid Colab)

| Task | **Free `T4` (15 GB VRAM / 12.7 GiB RAM)** | **Free `TPU v5e-1` (16 GB HBM, BF16)** | **Paid `L4` (24 GB)** | **Paid `A100` (40–80 GB)** | **OpenRouter Budget Failover (Config-driven)** |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **`llm_batch`** | `qwen3:8b` (`Q4_K_M`, ~5 GB) | `Qwen3-8B` BF16 (`transformers` + `torch_tpu`) | `qwen3:14b` (`Q4_K_M`) | `qwen3:14b` / `32b Q4` | DeepSeek Flash / Gemini Flash (configurable) |
| **`comfy_still`** | `SDXL-Lightning` 4–8 step *(fast)* or `FLUX.1-schnell` Q4/NF4 *(quality)* | **Defer → `T4`** *(or OpenRouter per `tpu_media_policy`)* | `FLUX.1-schnell` / `dev` FP8 | `FLUX.1-dev` FP16 + LoRA | Gemini Flash Image (configurable) |
| **`comfy_clip`** | `LTX-Video 2B` distilled *(~5–15m/5s)* or `Wan 2.1 1.3B` *(~10–30m/5s)* | **Defer → `T4`** *(or OpenRouter per `tpu_media_policy`)* | `LTX-Video` / `Wan 2.1–2.2 14B` GGUF Q5/Q6 | `Wan 2.1–2.2 14B` FP8 720p | Seedance Flash / HappyWan Prime (configurable) |
| **`tts_batch`** (`xtts_batch` alias) | **`Qwen3-TTS 0.6B/1.7B`** (*Apache 2.0, cloning + VoiceDesign!*), `Kokoro-82M` (*Apache 2.0*), optional `XTTS v2` (*CPML non-commercial*) | **Defer → `T4`** *(or `gTTS` per `tpu_media_policy`)* | `Qwen3-TTS 1.7B` or `Zonos v0.1` (*Apache 2.0*) | Same (fast batch) | `gTTS` CPU fallback (free) |
| **`whisper_transcribe`** | `faster-whisper` `small`/`medium` INT8 | **Defer → `T4`** | `large-v3-turbo` | `large-v3` | Local skip / optional |

> [!WARNING]
> **Commercial YouTube TTS Licensing:** `XTTS v2` weights are **CPML (non-commercial)**. Plan 1 defaults to **`Qwen3-TTS` (Apache 2.0)** and keeps **`Kokoro-82M` (Apache 2.0)** ready for ultra-fast fixed voices, leaving `XTTS v2` strictly opt-in.

> [!NOTE]
> **Honest Note on OpenRouter Model IDs:** Model IDs and prices change frequently on OpenRouter; rather than hardcoding brittle version IDs in Python, Plan 1 adds a `budget_defaults` section to [model_capabilities.yaml](file:///home/sarakb/projects/clawupload/app/configs/model_capabilities.yaml) (overridable via `StudioState` `cinema.*_model` or `.env`).

---

## Architecture Diagram (Plan 1)

```mermaid
flowchart LR
    subgraph Host["Laptop or CPU VPS"]
        UI["PWA Config: route.{llm,image,video,voice} toggles"] --> State["StudioState"]
        Env[".env (non-empty overrides win)"] --> Prec["env > StudioState > default"]
        State --> Prec
        Prec --> Pipe["Shorts / Long / Movie Pipelines"]
        Pipe --> Gate{"route.<task> == true?"}
        Gate -->|"false"| OR["OpenRouter Budget Profile / gTTS"]
        Gate -->|"true"| Client["ComputeHubClient"]
        Client -->|"Hit / Failed"| MB["compute_hub/ (Drive Mailbox)"]
        Client -->|"Offline (default enqueue_if_offline=false)"| OR
        Client -->|"TPU live + media task"| Policy{"tpu_media_policy"}
        Policy -->|"defer_to_t4"| Defer["Queue pending/ for next Free T4 run"]
        Policy -->|"openrouter"| OR
        Client -->|"GPU online & capable"| MB
        MB <-->|"rclone (excludes models/**)"| Drive["Google Drive: MyDrive/ai-compute-hub/"]
    end

    subgraph Colab["On-Demand Google Colab (Zero Tunnels, Stage-Batched VRAM)"]
        Drive <--> Worker["gpu_hub_worker.ipynb (30s Heartbeat + STOP sentinel)"]
        Worker --> T4["free_t4 (15GB): Ollama / SDXL / Qwen3-TTS / LTX-2B"]
        Worker --> TPU["free_tpu_v5e1 (16GB HBM): llm_batch ONLY"]
        Worker --> Pro["pro_l4 / pro_a100: 14B LLM / FLUX FP8 / Wan 14B / LoRA"]
    end
```

---

## User Review Required

> [!IMPORTANT]
> **Docker & Host Ownership:** Bind-mounted folders created by Docker (`compute_hub/`, `output/topics_processed_topicsdigest.csv`) end up owned by `root:root`. Plan 1 adds a `writable` check + exact `chown` warning in `studio hub status` and the Health UI card (without breaking Docker named volumes).

> [!WARNING]
> **ComfyUI Workflows:** Starter JSON templates in `config/colab_hub/workflows/` use `{{PROMPT}}` injection (matching [comfyui_client.py](file:///home/sarakb/projects/clawupload/app/services/studio_media/comfyui_client.py)). Exact node IDs and checkpoint filenames will be verified on your real Colab runtime during Live Activation.

---

## Proposed Changes

### 1. Config Precedence, Per-Task Boolean Routing & Mailbox Client
- **[MODIFY] [models.py](file:///home/sarakb/projects/clawupload/app/services/compute_hub/models.py):** Add `profile`, `accelerator`, `vram_gb`, `capabilities[]`, `engines{}` to `HubHeartbeat`; add `input_rel_dir()` + validated relative `asset_files[]` to `HubJob`; add `"unsupported"` and `"deferred_t4"` to `HubResultStatus`.
- **[MODIFY] [client.py](file:///home/sarakb/projects/clawupload/app/services/compute_hub/client.py):**
  - `_env_or_state(env_key, state_key, default)` covering `hub_dir`, `enabled`, `skip_local_ai`, `failover_to_openrouter`, `budget_mode`, `tpu_media_policy`, `tts_engine`, `allow_free_t4_clips`, `heartbeat_stale_sec`, `wait_seconds`, and the 4 boolean route flags: `route.llm`, `route.image`, `route.video`, `route.voice` (plus `route.transcribe`).
  - `should_route_to_hub(task_type) -> bool` helper so toggling any one task to `false` sends **only that task** straight to OpenRouter / `gTTS`!
  - `request_and_wait(..., enqueue_if_offline=False, cancel_pending_on_timeout=True)` — eliminates orphan pending jobs on offline failover; when `hb.profile == "free_tpu_v5e1"` and `tpu_media_policy == "defer_to_t4"` for non-LLM tasks, queues cleanly for `T4` and returns `deferred_t4` (caller handles batch wait vs failover explicitly!).
  - `stage_input_file()` (path-traversal + allowed-root guard — never secrets!), `cancel_pending()`, `clear_pending()`, `write_stop_sentinel()`, `clear_stop_sentinel()`, `is_dir_writable()`.
- **[MODIFY] [state.py](file:///home/sarakb/projects/clawupload/app/core/state.py), [main.py](file:///home/sarakb/projects/clawupload/app/control_api/main.py), [setup_status.py](file:///home/sarakb/projects/clawupload/app/services/control_plane/setup_status.py), [studio_status.py](file:///home/sarakb/projects/clawupload/app/services/control_plane/studio_status.py):**
  - Expose `compute_hub.budget_mode`, `compute_hub.tpu_media_policy`, `compute_hub.tts_engine`, `compute_hub.allow_free_t4_clips`, and `compute_hub.route.{llm,image,video,voice,transcribe}` in **Config** UI (clean boolean toggles!).
  - Label `runtime_overrides.dry_run` honestly (*"Movie / Control API only"*).
  - Show `colab_hub_<engine>` / `xtts` / `gtts_fallback` accurately in `effective_voice_provider`.
- **[MODIFY] [continuity_profile.py](file:///home/sarakb/projects/clawupload/app/services/production_harness/continuity_profile.py), [docker-compose.yml](file:///home/sarakb/projects/clawupload/docker-compose.yml), [.env.example](file:///home/sarakb/projects/clawupload/.env.example):**
  - Wire `cinema.*` from `StudioState` when env vars are blank.
  - Switch `docker-compose.yml` `COLAB_HUB_*` vars from `${VAR:-1}` to `${VAR:-}` so Docker doesn't shadow UI toggles.
- **[MODIFY] [model_capabilities.yaml](file:///home/sarakb/projects/clawupload/app/configs/model_capabilities.yaml):** Add `budget_defaults` for cheap high-performing OpenRouter failover models (script, image, video), overridable from `StudioState` / env.
- **[MODIFY] [HealthScreen.tsx](file:///home/sarakb/projects/clawupload/client/src/screens/HealthScreen.tsx), [client.ts](file:///home/sarakb/projects/clawupload/client/src/api/client.ts), [app/cli/main.py](file:///home/sarakb/projects/clawupload/app/cli/main.py):** Show profile, capabilities, route toggle summary, `STOP` status, and `writable: false` `chown` banner; add `studio hub clean`, `studio hub stop`, `studio hub resume`.

### 2. Vertical Generator Hooks (Zero-Touch Preserved)
- **[MODIFY] [image_generator.py](file:///home/sarakb/projects/clawupload/app/services/media/image_generator.py):** Shared `_try_hub_still()` used by `generate_single_image()`, `generate_images()` (Shorts), and `generate_scene_images()` (Long). Respects `route.image`.
- **[MODIFY] [colab_hub.py](file:///home/sarakb/projects/clawupload/app/services/studio_media/colab_hub.py) & [openrouter_video_generator.py](file:///home/sarakb/projects/clawupload/app/services/video/openrouter_video_generator.py):** Respect `route.image` / `route.video`; stage `refs` & `still_path` only when GPU hub online & capable; `enqueue_if_offline=False`.
- **[MODIFY] [voice_generator.py](file:///home/sarakb/projects/clawupload/app/services/audio/voice_generator.py):** Respect `route.voice`; include `language` + `speaker_wav` hash in `_content_hash()`; emit `tts_batch` (default `qwen3_tts` Apache 2.0, supports `kokoro`, `zonos`, `xtts_v2`) + stage `speaker_wav`; skip `_check_xtts_service()` in `generate_all_scene_voices()` when `skip_local_ai()` is True!
- **[NEW] [llm_hook.py](file:///home/sarakb/projects/clawupload/app/services/compute_hub/llm_hook.py) + [MODIFY] [llm_orchestrator.py](file:///home/sarakb/projects/clawupload/app/services/cinema/llm_orchestrator.py) & [script_writer.py](file:///home/sarakb/projects/clawupload/app/services/content/script_writer.py):** Respect `route.llm`; fail over instantaneously to budget OpenRouter default when offline.

### 3. Dual-Budget Colab Worker Notebook, Presets & Sync Daemon
- **[MODIFY] [profiles.yaml](file:///home/sarakb/projects/clawupload/config/colab_hub/profiles.yaml):** Explicit `free_t4`, `free_tpu_v5e1`, `pro_l4`, `pro_a100` hardware presets + TTS engine licenses.
- **[MODIFY] [gpu_hub_worker.ipynb](file:///home/sarakb/projects/clawupload/notebooks/gpu_hub_worker.ipynb):** 5-cell `nbformat 4`, hardware auto-detect, **stage-batched VRAM unloading** (`release_vram()`), 30s heartbeat thread, `STOP` sentinel, all 8 task handlers (`hello_gpu`, `llm_batch` for Ollama GPU + `transformers`/`torch_tpu` TPU, `comfy_still`, `comfy_clip`, `tts_batch` + `xtts_batch` alias supporting **`qwen3_tts` voice cloning + voice design**, `kokoro`, `zonos`, `xtts_v2`, `whisper_transcribe`, `blender_render`, `python_script`). Zero `NotImplementedError`.
- **[NEW] `config/colab_hub/workflows/`:** `README.md` + 4 documented starter workflow JSON templates (`sdxl_lightning_still.json`, `flux_schnell_q4_still.json`, `ltx_video_2b_clip.json`, `wan_2_1_14b_gguf_clip.json`).
- **[NEW] [rclone_hub_daemon.sh](file:///home/sarakb/projects/clawupload/scripts/rclone_hub_daemon.sh):** Optional 15s polling wrapper around `rclone_hub_sync.sh` stopping on Ctrl-C or `STOP` sentinel.

### 4. Governance, Fitness Sensor, Docs & Diagrams
- **[NEW] [compute_hub_fitness.py](file:///home/sarakb/projects/clawupload/harness/sensors/compute_hub_fitness.py)** + wire into [verify.sh](file:///home/sarakb/projects/clawupload/harness/verify.sh).
- **[MODIFY] [phases.json](file:///home/sarakb/projects/clawupload/harness/state/phases.json), [AGENTS.md](file:///home/sarakb/projects/clawupload/AGENTS.md), [CAPABILITY_PAIRING.md](file:///home/sarakb/projects/clawupload/harness/state/CAPABILITY_PAIRING.md), [AGENT_ROUTING.md](file:///home/sarakb/projects/clawupload/harness/state/AGENT_ROUTING.md), [PLAN_INDEX.md](file:///home/sarakb/projects/clawupload/harness/state/PLAN_INDEX.md), [session-handoff.md](file:///home/sarakb/projects/clawupload/harness/state/session-handoff.md).**
- **[NEW] [COMPUTE_HUB_GUIDE.md](file:///home/sarakb/projects/clawupload/docs/COMPUTE_HUB_GUIDE.md):** Plain-English guide covering Free vs Pro, `TPU v5e-1` → `T4` deferral, boolean route toggles, `rclone`, local testing Steps A–E, and troubleshooting.
- **[MODIFY] [ARCHITECTURE.md](file:///home/sarakb/projects/clawupload/docs/ARCHITECTURE.md), [OPERATIONS_MANUAL.md](file:///home/sarakb/projects/clawupload/docs/OPERATIONS_MANUAL.md) §16, [README.md](file:///home/sarakb/projects/clawupload/README.md), [sync_diagrams.py](file:///home/sarakb/projects/clawupload/scripts/sync_diagrams.py)** (regenerate all 10 SVGs, updating `distributed_gpu_topology.svg`, `control_plane_and_state.svg`, `assets_and_media_routing.svg`, `system_overview.svg`).

### 5. TDD Tests
- Update `test_hub_client.py`, `test_colab_hub_backend.py`, `test_compute_hub_status.py`.
- Add `test_generator_hooks.py` (boolean `route.*` toggles, Shorts/Long `generate_images`, `speaker_wav` hash isolation, `skip_local_ai`, `llm_hook`, `tpu_media_policy="defer_to_t4"` vs `"openrouter"`).
- Add `test_worker_notebook.py` (`nbformat 4`, 8 handlers, zero `NotImplementedError`, zero tunnels, stage-batching, heartbeat thread, `STOP`).

---

## Verification Plan

1. `PYTHONPATH=app venv/bin/pytest tests/test_compute_hub/ tests/test_control_api/test_compute_hub_status.py tests/test_control_api/test_setup_and_config.py tests/test_cli/test_hub_commands.py tests/test_production_harness/`
2. `python3 scripts/sync_diagrams.py` (XML validation + visual render check of `distributed_gpu_topology.svg`).
3. `docker compose config --quiet` and `cd client && npm run build`.
4. `bash harness/verify.sh` (all 8 sensors including `compute_hub_fitness.py`, Ruff, MyPy, `tsc`, full pytest, Layer 3 smoke).
5. Manual local check: `chown` `compute_hub/` → start Control API → flip `compute_hub.route.image` off in Config → confirm instant OpenRouter routing with 0 files in `jobs/pending/` → simulate `free_tpu_v5e1` + `defer_to_t4` vs `openrouter`.
