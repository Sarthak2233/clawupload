# Implementation Plan: Colab Compute Hub First → OpenRouter Fallback (Zero Local Models)

> **Status:** Approved & implemented on branch `colab-compute-hub` (live Google Drive + `rclone` setup pending).  
> **Branch:** `colab-compute-hub` (branched cleanly from `origin/upgraded-control-plane` @ `d63ce67`).  
> **Architecture Decision:** **Colab Batch Hub first → OpenRouter direct fallback. Zero local AI models** (skip local Ollama, local ComfyUI, and local laptop XTTS server).  
> **Source research:** [`zgUVAMLCWGk` — *"The Most Underrated Feature of Your Gemini Plan"*](https://www.youtube.com/watch?v=zgUVAMLCWGk&t=337s), [`googlecolab/colab-mcp`](https://github.com/googlecolab/colab-mcp), Google's Sept 22, 2026 Colab compute-unit announcement, and Google Colab FAQ/Terms. *(Note: synthesized from metadata/official docs, not the verbatim transcript at `t=337s`.)*

---

## 1. Can It Be Done? — Yes (with One Honest Voice Caveat)

**Yes:** ClawUpload can check/use the **Google Colab Batch Compute Hub** first (over a zero-tunnel Google Drive mailbox) and **automatically fall back to OpenRouter API** if Colab is offline, times out, or fails—with **no local AI models** running on your laptop or VPS.

> [!WARNING]
> **One honest caveat — Voice (TTS):**  
> OpenRouter handles **LLMs** (`/v1/chat/completions`), **still images**, and **video clips** (`/v1/videos`), **not** XTTS voice cloning in this repo. Therefore:
> - When Colab is **online** (or its WAVs are already in Drive/`voice_cache`) → use **Colab XTTS v2** (`xtts_batch`).
> - When Colab is **offline/failed** and local laptop XTTS is skipped → fall back to **`gTTS`** (CPU-only, zero local GPU, zero cost, built-in today) so the pipeline always completes without manual intervention. *(A cloud TTS provider such as ElevenLabs/OpenAI Audio can be plugged in later if desired.)*

---

## 2. Exact Priority & Failover Ladder (Zero Local Models)

```mermaid
flowchart TD
    REQ["ClawUpload Pipeline Request<br/>(Shorts / Long / Movie)"] --> CAT{"Already in<br/>studio_catalog / voice_cache?"}
    CAT -- "Yes (instant, $0)" --> DONE["Use Cached Asset"]
    CAT -- "No" --> HUB_OUT{"Completed in Drive Hub<br/>outputs/&lt;project&gt;/&lt;job_id&gt;/?"}
    HUB_OUT -- "Yes" --> INGEST["Ingest into catalog/cache<br/>&amp; use asset"]
    HUB_OUT -- "No" --> HUB_FAIL{"Job in jobs/failed/<br/>OR heartbeat offline/stale<br/>OR timeout exceeded?"}
    HUB_FAIL -- "No (Colab LIVE &amp; working)" --> WAIT["Poll Drive mailbox up to<br/>COLAB_HUB_WAIT_SECONDS"]
    WAIT --> HUB_OUT2{"Arrived in time?"}
    HUB_OUT2 -- "Yes" --> INGEST
    HUB_OUT2 -- "No (timeout)" --> OR_FALLBACK
    HUB_FAIL -- "Yes (instant failover)" --> OR_FALLBACK["Tier 2: OpenRouter API<br/>• LLM: chat/completions<br/>• Stills: image_model<br/>• Clips: video_model<br/>• Voice: gTTS (CPU fallback)"]
    OR_FALLBACK --> OR_OK{"Succeeded?"}
    OR_OK -- "Yes" --> DONE
    OR_OK -- "No (no key / billing / outage)" --> SAFE["Tier 3 Safety Net:<br/>Placeholder visuals + gTTS"]
```

### Per-Asset Fallback Table

| Asset Type | Tier 1 (Preferred) | Tier 2 (Auto-Fallback if Colab offline/failed/timeout) | Tier 3 (Final Safety Net) | Local GPU Needed? |
|---|---|---|---|---|
| **LLM** *(scripts, titles, mood, cinema beats)* | Cached / Colab `llm_batch` (Ollama Qwen/Llama/Gemma) | **OpenRouter** `/v1/chat/completions` | Structured error / retry | **No** |
| **Still Images** | `studio_catalog` reuse / Colab `comfy_still` (FLUX/SDXL) | **OpenRouter** `image_model` (`google/gemini-2.5-flash-image`) | Colored placeholder PNG/JPG | **No** |
| **Silent Video Clips** | `studio_catalog` reuse / Colab `comfy_clip` (Wan/LTX-Video) | **OpenRouter** `video_model` (`bytedance/seedance-1-5-pro`) | Still-image fallback (existing behavior) | **No** |
| **Voice (TTS)** | `voice_cache` / Colab `xtts_batch` (XTTS v2) | **`gTTS`** (CPU; OpenRouter has no XTTS cloning endpoint here) | `gTTS` | **No** |

### Why Zero-Tunnel Mailbox + Instant Failover Works Seamlessly
- **No ngrok / Cloudflare Tunnel** (respects Google Colab ToS clause prohibiting *"web service offerings / remote proxies"*).
- **No local GPU / Ollama / ComfyUI / XTTS** to install, heat up, or keep running on your laptop or VPS.
- **No hanging requests:** If `heartbeat.json` on Drive is missing or stale (> `COLAB_HUB_HEARTBEAT_STALE_SEC`, default `180s`), ClawUpload **immediately** knows Colab is offline and fails straight over to OpenRouter (no 30–60s connection hang!).
- **Wait mode still available when Colab *is* live:** If `heartbeat.json` is fresh, ClawUpload drops the job in `jobs/pending/` and polls up to `COLAB_HUB_WAIT_SECONDS` (configurable; e.g., `600s` for clips, `180s` for stills), then fails over to OpenRouter if the job lands in `jobs/failed/` or times out.
- **Strict account & secret isolation:**
  - `MyDrive/ai-compute-hub/` lives on the Google account with your **paid Google AI plan** (Pro = 200 CCU/mo; Ultra = 1,000 CCU/mo + background execution).
  - **YouTube channel accounts** (`TOPICSDIGEST`, `KIDS`, etc. in `output/channels/<CH>/`), `.env`, `OPENROUTER_API_KEY`, and `CONTROL_API_BEARER_TOKEN` stay **strictly on the VPS/machine** — never copied to Drive or Colab.
  - **Coding agent (`agy` / Claude Code / Cursor + `colab-mcp`)** runs **only on your laptop** (optional, for launching/debugging Colab notebooks via your browser tab) — never needed on the headless VPS.

---

## 3. VPS & Multi-Purpose Topology (CPU-Only VPS + On-Demand Colab)

```text
[Phone / Desktop PWA] ──Tailscale──► [CPU-Only VPS (24/7 Docker)]
                                      • control_api (:8080) + redis + worker + scheduler
                                      • output/channels/<CH>/ (secrets stay HERE)
                                      • output/clawupload_studio.db + voice_cache
                                      • /app/compute_hub/ (jobs/ + outputs/ + heartbeat.json)
                                               │
                         ┌─────────────────────┴─────────────────────┐
                         │ rclone (~60s sync; excludes models/)      │ Direct HTTPS (fallback)
                         ▼                                           ▼
        [Google Drive: MyDrive/ai-compute-hub/]            [OpenRouter API]
                         ▲                                 (LLM / Image / Video)
                  drive.mount()                            + gTTS CPU voice
                         │
        [Google Colab GPU VM (on demand, NO tunnel)]
         • gpu_hub_worker.ipynb (Ollama + ComfyUI + XTTS v2 + Blender + Whisper)
         • Updates heartbeat.json every 30s; auto-disconnects when idle
         • Optional laptop agent drives/debugs via googlecolab/colab-mcp
```

**Multi-purpose reuse (`MyDrive/ai-compute-hub/`):** The exact same queue + notebook handles non-ClawUpload workloads simply by adding task types:
- `llm_batch` (Ollama), `comfy_still` (FLUX/SDXL), `comfy_clip` (Wan/LTX-Video), `xtts_batch` (XTTS v2)
- `blender_render` (headless Blender Cycles), `whisper_transcribe`, `upscale_media`, `train_lora` (Cinema character LoRAs!), `python_script` (backtesting/ML sweeps).

---

## 4. Exact Code Changes (Zero-Touch Preserved on Existing Pipelines)

### New Modules & Assets
| File | Layer | Purpose |
|---|---|---|
| `app/services/compute_hub/__init__.py` | `services` | Package init |
| `app/services/compute_hub/client.py` | `services` | Pure Drive-mailbox client: read `heartbeat.json` staleness, write `jobs/pending/*.json` atomically, check `jobs/failed/`, poll `outputs/<project>/<job_id>/`, return structured `HubResult(status="hit"\|"failed"\|"offline"\|"timeout", paths=...)`. **No HTTP tunnels, no secrets in manifests.** |
| `app/services/compute_hub/models.py` | `services` | Typed dataclasses (`HubJob`, `HubHeartbeat`, `HubResult`, `HubStatus`) |
| `app/services/studio_media/colab_hub.py` | `services` | `ColabHubVisualBackend` implementing `VisualBackend` protocol: tries `compute_hub` first (catalog/mailbox), on `offline`/`failed`/`timeout` delegates directly to `OpenRouterVisualBackend` (or `PlaceholderVisualBackend` if no OpenRouter key). |
| `notebooks/gpu_hub_worker.ipynb` | notebook | Single reusable Colab dispatcher notebook: mounts Drive, writes `heartbeat.json`, runs `llm_batch` (Ollama), `comfy_still`, `comfy_clip`, `xtts_batch`, `blender_render`, `whisper_transcribe`, `python_script` on `127.0.0.1`, enforces `max_minutes`/`max_jobs` CCU guard, calls `runtime.unassign()` when idle. |
| `config/colab_hub/profiles.yaml` | config | GPU tier defaults (`T4_light`, `L4_media`, `A100_heavy`) & default model presets (non-secret). |
| `scripts/rclone_hub_sync.sh` | ops script | Headless VPS sync helper (syncs `jobs/`, `outputs/`, `heartbeat.json`; explicitly `--exclude models/**`). |
| `scripts/setup_colab_mcp.md` (or doc section) | doc | Copy-paste `colab-mcp` JSON snippet for laptop agents (`uvx git+https://github.com/googlecolab/colab-mcp`). |

### Minimal Backward-Compatible Extensions
| File | Change |
|---|---|
| `app/services/studio_media/router.py` | Add `"colab_hub"` backend option (`resolve_visual_backend("colab_hub")` → `ColabHubVisualBackend`, auto-falling back to `OpenRouterVisualBackend` / `PlaceholderVisualBackend`). |
| `app/services/production_harness/infra_health.py` | Add `check_colab_hub(hub_dir, stale_sec)` reading `heartbeat.json` (no network call, instant!). |
| `app/services/production_harness/capability_resolver.py` | Add `colab_hub` pairing check + resolution ladder: **`colab_hub` → `openrouter` → `placeholder`** (no longer blocks waiting on local ComfyUI when `allow_downgrade` / `colab_hub` mode is chosen!). |
| `app/services/control_plane/studio_status.py` | Surface `colab_hub` heartbeat status (`online`/`offline`, `gpu`, `pending`, `age_sec`) in `infra`; keep `xtts` probe optional/off when `COLAB_HUB_SKIP_LOCAL_AI=1` (eliminates the ~3.9s offline XTTS wait!). |
| `app/services/control_plane/setup_status.py` | Add `colab_hub` config fields (enabled toggle, hub path, heartbeat stale sec, wait timeout, failover-to-OpenRouter toggle — defaults match Colab-first + OpenRouter fallback). |
| `app/control_api/main.py` | Allowlist new `compute_hub.*` config keys; expose `GET /v1/compute-hub/status` (read-only mailbox counts + heartbeat). |
| `app/cli/main.py` | Add `studio hub status\|export\|ingest` subcommands (calls `services.compute_hub`). |
| `app/core/state.py` | Add `compute_hub` defaults under `DEFAULT_STATE` (`enabled: true`, `skip_local_ai: true`, `failover_to_openrouter: true`, `heartbeat_stale_sec: 180`, `wait_seconds: 180`, `hub_dir: "compute_hub"`). |
| `docker-compose.yml` | Mount `./compute_hub:/app/compute_hub:z` into `clawupload`, `worker`, `scheduler`, `control_api`; mark `xtts-service` strictly legacy/optional (unused when `skip_local_ai: true`). |
| `.env.example` & `.gitignore` | Add `COLAB_HUB_*` vars; gitignore `compute_hub/`. |
| `client/src/screens/HealthScreen.tsx` & `client/src/api/client.ts` | Lightweight read-only **Colab Compute Hub** status card (Online/Offline, GPU, pending/done/failed counts, last heartbeat, active fallback `"OpenRouter"`). |
| `app/services/studio_media/comfyui_client.py` | Keep existing still workflow helpers untouched; document reuse inside `gpu_hub_worker.ipynb` on `127.0.0.1`. *(Do NOT rewrite Shorts/Long pipeline control flow!)* |

> **Thin Publish Integration (keeping Zero-Touch Policy intact):**  
> Add a thin, opt-in `try_hub_before_openrouter` helper called by `image_generator.py`, `openrouter_video_generator.py`, and `voice_generator.py` only when `COLAB_HUB_ENABLED=1` (or `state.get("compute_hub.enabled")`): if the hub returns `"hit"`, use the returned file immediately; on `"offline" | "failed" | "timeout"`, proceed straight to the existing OpenRouter / `gTTS` code path untouched!

---

## 5. Full Docs & AI Harness Governance Sync Checklist

Every file below will be updated in lockstep on `colab-compute-hub` so code, docs, diagrams, and agent governance share **one single source of truth**:

### Harness & AI Governance
- [ ] **`AGENTS.md`**: Update architecture/tracks note + allow-list (`app/services/compute_hub/**`, `notebooks/gpu_hub_worker.ipynb`, `config/colab_hub/**`, `compute_hub/` mount), record *"Colab Batch Hub first → OpenRouter fallback; zero local AI models by default"*.
- [ ] **`harness/state/phases.json`**: Record new `compute_hub` architectural invariant (`primary: "colab_batch_hub"`, `fallback: "openrouter"`, `voice_fallback: "gtts"`, `local_ai_default: false`, `tunnel_allowed: false`); keep existing M3–M7 / P9 statuses honest.
- [ ] **`harness/state/CAPABILITY_PAIRING.md`**: Update pairing matrix from laptop XTTS + local ComfyUI default → **Colab Hub → OpenRouter → Safety Net (Placeholder + gTTS)**; note ComfyUI clip workflow now executes inside Colab batch worker (`127.0.0.1`).
- [ ] **`harness/state/PRODUCTION_HARNESS.md`**: Update `CapabilityResolver` resolution ladder for Cinema runs (`colab_hub` → `openrouter` → `placeholder`).
- [ ] **`harness/state/AGENT_ROUTING.md`**: Point agents to the Colab Compute Hub spec and mark laptop-GPU/tunnel instructions superseded.
- [ ] **`harness/state/CONTROL_PLANE_UI.md`**: Document the new read-only Colab Hub status card in **Health & Farmer** + `compute_hub.*` keys in **Config**.
- [ ] **`harness/state/PLAN_INDEX.md`**, **`progress.md`**, **`session-handoff.md`**: Index the approved Colab Hub plan and current branch state.
- [ ] **`harness/sensors/pairing_fitness.py`** *(check/update)*: Verify it enforces valid `colab_hub` / `openrouter` / `placeholder` pairing rules and never rejects `skip_local_ai: true`. *(Run all 7 sensors via `bash harness/verify.sh`!)*

### Project Documentation & Diagrams
- [ ] **`README.md`**: Update architecture highlight, "How to Run Every Part" (replace mandatory laptop XTTS section with Colab Batch Hub + `rclone` VPS sync + optional laptop `colab-mcp`, keeping OpenRouter fallback clearly explained, updating services/ports table).
- [ ] **`ClawUpload_System_Design.md`**: Replace "Three-Node Tailnet (Laptop GPU)" as primary compute plane with **"VPS (CPU) + Google Drive Mailbox + On-Demand Colab GPU + OpenRouter Fallback"** (laptop optional for `colab-mcp` / dev).
- [ ] **`docs/ARCHITECTURE.md`**: Add `services/compute_hub/` vertical seam and `ColabHubVisualBackend`.
- [ ] **`docs/OPERATIONS_MANUAL.md`**: Add **Colab Compute Hub** runbook (`rclone` setup, `--exclude models/**`, `studio hub status|export|ingest`, `gpu_hub_worker.ipynb`, CCU safety caps, `colab-mcp` snippet, failover troubleshooting).
- [ ] **`docs/multi_channel_operations_guide.md`**: Reaffirm strict separation: YouTube channel credentials never enter Google Drive; Drive holds only compute jobs/outputs.
- [ ] **`docs/movie_engine.md`** & **`docs/STUDIO_CAPABILITY_MATRIX.md`**: Document `colab_hub` backend option, Wan/LTX video clip workflow inside Colab, and Cinema character LoRA training synergy.
- [ ] **`scripts/sync_diagrams.py`** → regenerate all 10 SVGs (especially `distributed_gpu_topology.svg`, `system_overview.svg`, `studio_catalog_and_media.svg`, `control_plane_and_state.svg`) so visuals match the new topology with zero stale "Laptop GPU required" labels!
- [ ] **`docs/architecture_viewer.html`**: Update topology caption if referencing laptop GPU node.

---

## 6. TDD & Verification Plan

1. **Write tests first (no live Drive/Colab/OpenRouter network calls):**
   - `tests/test_compute_hub/test_hub_client.py`: atomic job write, heartbeat fresh vs stale vs missing, `jobs/failed/` detection, output hit, timeout expiry, secret-key rejection (raises if a manifest accidentally contains `OPENROUTER_API_KEY` / `YOUTUBE_ACCESS_TOKEN` / `CONTROL_API_BEARER_TOKEN`!).
   - `tests/test_compute_hub/test_colab_hub_backend.py`: `ColabHubVisualBackend` returns Colab asset on hit, fails straight over to `OpenRouterVisualBackend` on `offline`/`failed`/`timeout`, falls over to `PlaceholderVisualBackend` when OpenRouter key missing.
   - `tests/test_production_harness/test_capability_resolver.py`: add `colab_hub` online vs offline → OpenRouter downgrade tests.
   - `tests/test_control_api/test_compute_hub_status.py`: `/v1/compute-hub/status` auth + counts + heartbeat freshness + `skip_local_ai` skips slow XTTS probe.
   - `tests/test_cli/test_hub_commands.py`: `studio hub status|export|ingest`.
2. **Verify everything passes:**
   - `venv/bin/python scripts/sync_diagrams.py` (all 10 SVGs valid XML, zero double braces)
   - `cd client && npm run build`
   - `bash harness/verify.sh` (Ruff, MyPy, `tsc --noEmit`, all 7 fitness sensors, full pytest suite, CLI smoke)
   - `docker compose config --quiet`
3. **Final manual smoke (by you, after merge/deploy):**
   - Upload `notebooks/gpu_hub_worker.ipynb` to Google Drive under `MyDrive/ai-compute-hub/notebooks/`
   - Test 1 real T4 batch job via Colab (or laptop `colab-mcp`) and confirm `heartbeat.json` + output sync back cleanly
   - Test 1 run with Colab OFF and confirm seamless automatic fallback to OpenRouter + `gTTS`!

---

## 7. Open Decisions Needed Before I Start Coding

Please confirm these 3 quick choices:
1. **Google AI tier:** Plus (50 CCU), Pro (200 CCU), or Ultra (1,000 CCU + background execution) — sets default presets in `config/colab_hub/profiles.yaml`.
2. **Offline failover behavior (`COLAB_HUB_WAIT_SECONDS`):**
   - **(Recommended)** **Fail fast when offline** (`heartbeat.json` missing/stale → **0s wait**, jump straight to OpenRouter), and wait up to **`180s` (stills) / `600s` (clips)** only when `heartbeat.json` says Colab is actively running.
   - Alternative: Always wait even if Colab is offline (blocks run until you manually open Colab).
3. **Queue storage:** **Google Drive** (`MyDrive/ai-compute-hub/`, synced on VPS via `rclone`) vs. **Cloudflare R2 / S3 / B2**?
