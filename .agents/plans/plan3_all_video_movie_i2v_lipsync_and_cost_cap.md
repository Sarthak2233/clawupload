# Plan 3: Locked Best-Value All-Video Movie Pipeline (`I2V` Chaining, `MuseTalk` Lip-Sync & Hard Cost Cap)

> **Status:** Draft for approval — built from your `/grill-me` answers (Q1–Q8) and verified pricing in [RESEARCH_VIDEO_COMPUTE_PRICING.md](file:///home/sarakb/projects/clawupload/docs/RESEARCH_VIDEO_COMPUTE_PRICING.md). No repo files modified yet.  
> **Branch:** `colab-compute-hub` (on top of pushed commit `e778ceb`).  
> **Risk Tier:** `moderate` — zero-touch preserved on Shorts/Long control flow; shared generator/hub upgrades + end-to-end audit tracing automatically cover **Shorts, Long-form, AND Movies**.

---

## Scope Clarity: What Applies to Shorts / Long vs. Movie Only

| Capability | Shorts | Long-Form | Movie (`movie_*`) |
| :--- | :---: | :---: | :---: |
| **Dynamic model resolution** (`resolve_image_model` / `resolve_video_model`) | Yes | Yes | Yes |
| **Pre-run `\$` cost estimator & spend ledger** | Yes (available) | Yes (available) | Yes (**hard-enforced cap**) |
| **OpenRouter `frame_images` I2V + `/videos/models` probe** | Opt-in *(unchanged default)* | Opt-in *(unchanged default)* | **Yes (default + last-frame chain)** |
| **End-to-end decision audit log & model I/O tracing (`events.jsonl`)** | **Yes (automatic)** | **Yes (automatic)** | **Yes (automatic)** |
| **`hybrid` vs `all_video` render mode & `90s` Pilot preset** | — | — | Movie only |
| **FFmpeg last-frame shot chaining (`location_id`)** | — | — | Movie only |
| **`MuseTalk` lip-sync + OpenRouter native lip-sync failover** | — | — | Movie only (talking close-ups) |

---

## Goal Description

Lock the **lowest-cost, highest-continuity automated architecture** for an **all-video 11-minute (660s) movie** with consistent characters, smooth shot-to-shot transitions, character-locked voices, and talking-shot lip-sync — **without** losing money to disconnected T2V retries, stale import-time models, or surprise API bills:

| Layer | Locked Choice | Why It Wins |
| :--- | :--- | :--- |
| **Bulk Silent Video** | OpenRouter **`bytedance/seedance-1-5-pro`** (`generate_audio: false`) | **\$0.01153/s** (480p & 720p) → **~\$8.03** / 660s movie at 1× (~\$16 w/ 2× retakes), automated via existing API key |
| **LLM, Voices & Keyframes** | **Free Colab `T4` / `TPU v5e-1`** (`qwen3:8b`, **`Qwen3-TTS` Apache 2.0**, `SDXL-Lightning`) → budget OpenRouter fallback | **\$0** when Colab tab is live; voice seeds stay commercially safe & timbre-locked |
| **Shot Continuity** | `frame_images` (`first_frame`) + **FFmpeg last-frame chaining** across consecutive shots in the same `location_id` | Eliminates random character/room jumps between shots; supports `movie_render_mode: hybrid | all_video` |
| **Lip-Sync (Talking Close-Up / Medium ONLY)** | **Tier 1:** Free Colab `T4` **`MuseTalk`** (MIT, ~8 GB VRAM, **\$0**)<br>**Tier 2 (if `T4` offline):** Auto-reroute talking shots to OpenRouter — **`alibaba/happywan` @ 480p** (~\$0.041–\$0.05/s, supports audio ref) or **`google/gemini-omni-1.2-flash` @ 720p** (**\$0.0695/s**, ~30% cheaper than HappyWan 720p!) | Zero wasted lip-sync on wide shots; logs explicit timbre-drift warning in `manifest.json` when native audio triggers |
| **Spend Protection** | **Pre-run `\$` estimator** + **hard `cinema.max_movie_cost_usd` cap (`\$20.00` default)** + **1-click `movie_pilot_90s` preset (~\$1.50–\$3.00)** | Never burns money blindly; stops cleanly before exceeding cap and saves all finished shots |
| **Provider Safety** | Pre-check `GET /api/v1/videos/models` before submitting; **never** mix `frame_images` + `input_references` unverified; pause loudly on HTTP `400` in `all_video` mode unless `allow_t2v_fallback=true` | Prevents silent credit burn on disconnected text-to-video |

---

## Architecture Diagram (Plan 3 — Locked All-Video Movie Flow)

```mermaid
flowchart TD
    UI["Cinema PWA / CLI (movie_pilot_90s | movie_16x9 | movie_9x16)"] --> Est["cost_estimator.py (pre-run $ check vs max_movie_cost_usd=$20)"]
    Est -->|"Over cap"| Block["422 / Abort loudly before spending $0.01"]
    Est -->|"Within cap"| Keys["Approve Story -> Board -> Picture Keyframes (pennies)"]

    Keys --> ShotLoop["Per Shot N (hybrid: video shots | all_video: every shot)"]
    ShotLoop --> Anchor{"Same location_id as Shot N-1?"}
    Anchor -->|"Yes + prev clip exists"| LastF["FFmpeg extract last frame -> first_frame"]
    Anchor -->|"No / first shot"| KeyF["Shot N approved keyframe -> first_frame"]

    LastF --> CapChk["Pre-check GET /api/v1/videos/models (cached)"]
    KeyF --> CapChk
    CapChk --> Vid{"Talking close-up/medium?"}

    Vid -->|"No (wide/action/b-roll)"| Silent["OpenRouter seedance-1-5-pro silent ($0.01153/s) + frame_images[first_frame]"]
    Vid -->|"Yes"| LipRoute{"route.lipsync ON & Free T4 MuseTalk live?"}
    LipRoute -->|"Yes ($0, locked voice)"| SilentThenMT["Silent clip -> Colab T4 MuseTalk + Qwen3-TTS WAV"]
    LipRoute -->|"No (T4 offline)"| LipCap{"Remaining $ budget covers reroute?"}
    LipCap -->|"Yes"| ORLip["480p: alibaba/happywan | 720p: gemini-omni-1.2-flash (warn timbre drift)"]
    LipCap -->|"No (protect $20 cap!)"| Pending["Keep silent clip + voice, log lipsync_pending"]

    Silent --> HTTP400{"HTTP 400 on frame_images?"}
    HTTP400 -->|"all_video & allow_t2v_fallback=false"| Pause["Pause loudly (zero silent T2V burn!)"]
    HTTP400 -->|"OK"| Mix["Track actual $ spent -> movie_assembler -> final.mp4"]
    SilentThenMT --> Mix
    ORLip --> Mix
    Pending --> Mix
```

---

## User Review Required

> [!IMPORTANT]
> **Two Real Pre-Existing Bugs Fixed in This Plan:**
> 1. [openrouter_video_generator.py](file:///home/sarakb/projects/clawupload/app/services/video/openrouter_video_generator.py) and [studio_media/openrouter.py](file:///home/sarakb/projects/clawupload/app/services/studio_media/openrouter.py) currently drop `still_path` and never send `frame_images` (making clips pure T2V).
> 2. `IMAGE_MODEL` ([image_generator.py](file:///home/sarakb/projects/clawupload/app/services/media/image_generator.py)) and `DEFAULT_VIDEO_MODEL` ([openrouter_video_generator.py](file:///home/sarakb/projects/clawupload/app/services/video/openrouter_video_generator.py)) are frozen at module import time — changing `cinema.*_model` in the UI Config screen currently does nothing until process restart/override. Plan 3 resolves both dynamically at call time!

> [!WARNING]
> **Native-Audio Voice Timbre Caveat (When Colab `T4` `MuseTalk` Is Offline):** When talking close-up shots auto-reroute to OpenRouter native lip-sync (`happywan` / `gemini-omni-1.2-flash`), native-audio clips can vary slightly in voice timbre from your `Qwen3-TTS` non-closeup lines. Plan 3 logs `lipsync_provider` and a clear `voice_timbre_warning` per shot in `manifest.json` so you know immediately which shots used `MuseTalk` (\$0, exact voice) vs. OpenRouter native lip-sync.

> [!NOTE]
> **Base64 vs. Public HTTPS URLs for `frame_images`:** OpenRouter supports base64 data URLs (`data:image/png;base64,...`) on many providers so we stay **100% zero-tunnel** (no public server needed!). If a specific provider returns HTTP `400` rejecting `frame_images`, Plan 3 pauses loudly in `all_video` mode instead of burning money on unanchored T2V.

---

## Open Questions

> [!NOTE]
> All core design decisions (Q1–Q8) were resolved in `/grill-me`. No open blockers remain — approve to execute!

---

## Proposed Changes

### Component 1 — Dynamic Model Resolution, Live Capability Cache & Config

#### [MODIFY] [model_capabilities.yaml](file:///home/sarakb/projects/clawupload/app/configs/model_capabilities.yaml)
- Lock verified pricing & failover table (overridable by `StudioState` / `.env`):
  - `defaults.video_model`: `"bytedance/seedance-1-5-pro"` (`$0.01153/s` silent @ 480p/720p)
  - `lipsync_failover`: `480p: "alibaba/happywan"` (`$0.05/s` est., accepts audio ref), `720p: "google/gemini-omni-1.2-flash"` (`$0.0695/s`, native audio)
  - `openrouter_deposit_fee_pct`: `5.5`
  - `pricing_per_sec` registry for pre-run cost estimation (`seedance-1-5-pro`, `happywan`, `gemini-omni-1.2-flash`, `wan-3.0`, plus still cost est. per frame)

#### [MODIFY] [pipelines.yaml](file:///home/sarakb/projects/clawupload/app/configs/pipelines.yaml)
- Add **`movie_pilot_90s`** profile:
  - `source: cinema`, `aspect_ratio: "16:9"`, `resolution: [1280, 720]`, `video_resolution: "720p"`, `max_duration_seconds: 90`, `min_duration_seconds: 45`, `max_scenes: 16`, `burn_subtitles: false`, `include_music: true`.
- Set `video_resolution: "720p"` default on `movie_16x9` and `movie_9x16`.

#### [MODIFY] [state.py](file:///home/sarakb/projects/clawupload/app/core/state.py), [main.py](file:///home/sarakb/projects/clawupload/app/control_api/main.py), [setup_status.py](file:///home/sarakb/projects/clawupload/app/services/control_plane/setup_status.py), [client.py](file:///home/sarakb/projects/clawupload/app/services/compute_hub/client.py)
- Add **`compute_hub.route.lipsync: true`** (plus `COLAB_HUB_ROUTE_LIPSYNC` env override and mapping in `_TASK_ROUTE_MAP` for `"musetalk_lipsync"`).
- Add cinema controls to `DEFAULT_STATE`, `CONFIG_ALLOWLIST`, `GLOBAL_CONFIG_KEYS`, `CONFIG_FIELDS`:
  - `cinema.render_mode`: `"hybrid"` (`"hybrid" | "all_video"`)
  - `cinema.max_movie_cost_usd`: `20.0` (number, `0.5`–`500.0`)
  - `cinema.allow_t2v_fallback`: `false` (bool)
  - `cinema.lipsync_failover_model`: `""` (optional override; blank auto-picks cheapest for target resolution)

#### [MODIFY] [image_generator.py](file:///home/sarakb/projects/clawupload/app/services/media/image_generator.py) & [openrouter_video_generator.py](file:///home/sarakb/projects/clawupload/app/services/video/openrouter_video_generator.py)
- Add dynamic resolvers `resolve_image_model()` and `resolve_video_model()` checking **non-empty env var → `StudioState` (`cinema.image_model` / `cinema.video_model`) → `model_capabilities.yaml` → hardcoded default** on **every call** (fixes the import-time freeze while keeping `IMAGE_MODEL` / `DEFAULT_VIDEO_MODEL` exported for backwards compat!).

---

### Component 2 — Pre-Run Cost Estimator & Hard Spend Ledger

#### [NEW] [cost_estimator.py](file:///home/sarakb/projects/clawupload/app/services/cinema/cost_estimator.py)
Pure, deterministic cost calculator & runtime spend ledger (`output/movies/<u_id>/<run_id>/spend_ledger.json`):
- `estimate_movie_cost(*, duration_sec, scene_count, render_mode, resolution, talking_shot_ratio, hub_online_lipsync, video_model, retake_multiplier=1.5) -> MovieCostEstimate`:
  - Computes `estimated_usd_1x`, `estimated_usd_with_retakes`, `stills_usd`, `video_usd`, `lipsync_failover_usd`, `within_cap`, `recommended_model`, and itemized breakdown (applying OpenRouter's 5.5% deposit fee).
- `MovieSpendLedger`:
  - `record(shot_index, kind, model, seconds, estimated_usd)` — persists atomically to `spend_ledger.json`!
  - `can_spend(estimated_usd) -> bool` — enforces `spent_usd + estimated_usd <= max_movie_cost_usd` **before** every paid API call!

---

### Component 3 — OpenRouter `frame_images` I2V Chaining, Pre-Check & Lip-Sync Failover

#### [NEW] [video_models_probe.py](file:///home/sarakb/projects/clawupload/app/services/video/video_models_probe.py)
- Queries `GET https://openrouter.ai/api/v1/videos/models` with a **15-minute in-memory TTL cache** (graceful offline fallback to `model_capabilities.yaml` if unreachable).
- Returns `supports_first_frame(model)`, `supports_audio_ref(model)`, `supports_generate_audio(model)` so we **never** send unsupported mixed payloads blindly!

#### [MODIFY] [openrouter_video_generator.py](file:///home/sarakb/projects/clawupload/app/services/video/openrouter_video_generator.py) & [studio_media/openrouter.py](file:///home/sarakb/projects/clawupload/app/services/studio_media/openrouter.py)
- Add optional `first_frame_path`, `last_frame_path`, `audio_ref_path`, `generate_audio=False`, `require_i2v=False`, `allow_t2v_fallback=False` to `submit_video_job()` and `generate_silent_video_clip()`:
  - Encodes local `first_frame_path` / `last_frame_path` as `data:image/png;base64,...` inside `frame_images: [{"frame_type": "first_frame", "url": ...}]`.
  - **Never** combines `frame_images` + `input_references` unless model probe explicitly allows both.
  - On HTTP `400` with `first_frame_path` set: raises a typed **`I2VRejectedError`** when `require_i2v and not allow_t2v_fallback` (zero silent T2V burn!).
- Wire `still_path` through `OpenRouterVisualBackend.generate_clip()` → `first_frame_path=still_path`!

#### [NEW] [frame_chaining.py](file:///home/sarakb/projects/clawupload/app/services/cinema/frame_chaining.py)
- `extract_last_frame(video_path: str, output_png: str) -> str | None`: clean FFmpeg call (`ffmpeg -sseof -0.15 -i <clip> -frames:v 1 -q:v 2 <out>`) with bounded timeout and safe cleanup.
- Used by `movie_assembler.py` when consecutive shots share the same `location_id` (and previous clip succeeded!).

#### [NEW] [lipsync_router.py](file:///home/sarakb/projects/clawupload/app/services/cinema/lipsync_router.py)
Clean single home for talking-shot lip-sync routing:
- `is_talking_closeup(shot, beat_item) -> bool`: true when `dialogue[]` is non-empty **and** `shot_type in ("close", "medium_close", "medium")` (skips wide/establishing/action shots!).
- `apply_lipsync_for_shot(...)`:
  1. If `should_route_to_hub("musetalk_lipsync")` **and** Colab GPU Hub advertises `"musetalk_lipsync"` → stages silent clip + locked `Qwen3-TTS` WAV → runs **`musetalk_lipsync`** on Free `T4` (**\$0**, exact voice preserved!).
  2. Else if `spend_ledger.can_spend(failover_cost)`: reroutes **that talking shot only** to **`alibaba/happywan` (480p)** or **`google/gemini-omni-1.2-flash` (720p)** (respecting `cinema.lipsync_failover_model` override), records spend + `voice_timbre_warning`.
  3. Else (over `max_movie_cost_usd` cap): preserves silent clip + locked voice track, logs `lipsync_pending` (zero over-budget spend!).

---

### Component 4 — Movie Assembler, Director, Colab `MuseTalk` & UI/CLI

#### [MODIFY] [movie_assembler.py](file:///home/sarakb/projects/clawupload/app/services/cinema/movie_assembler.py) & [director.py](file:///home/sarakb/projects/clawupload/app/services/production_harness/director.py)
- Run `estimate_movie_cost()` inside `ProductionDirector` **before** any paid video render; fail fast (status `blocked_budget_cap`) if `estimated_usd_with_retakes > max_movie_cost_usd` (unless explicit override flag).
- Honor `render_mode`: `"all_video"` sets `want_clip = True` on every shot; `"hybrid"` respects shot-list flags.
- Pass `first_frame_path` from **last frame of Shot N-1** (same `location_id`) else Shot N's approved keyframe.
- Invoke `lipsync_router.apply_lipsync_for_shot()` on talking close-up/medium shots and write `spend_summary` + `lipsync_report` into `manifest.json`.
- Zero-touch on Shorts/Long!

#### [MODIFY] [gpu_hub_worker.ipynb](file:///home/sarakb/projects/clawupload/notebooks/gpu_hub_worker.ipynb) & [profiles.yaml](file:///home/sarakb/projects/clawupload/config/colab_hub/profiles.yaml)
- Add `ENABLE_MUSETALK = False` flag + `ensure_musetalk()` / `unload_musetalk()` (MIT license, ~7.6–8 GB VRAM on Free `T4`, strictly `127.0.0.1`, calls `release_vram()` before switching!).
- Add **`musetalk_lipsync`** handler taking `inputs.video_ref` + `inputs.audio_ref` → outputs `synced.mp4`.
- Update `STAGE_ORDER` & `free_t4` / `pro_l4` / `pro_a100` capability lists to include `"musetalk_lipsync"`.

#### [MODIFY] [main.py](file:///home/sarakb/projects/clawupload/app/control_api/main.py), [client.ts](file:///home/sarakb/projects/clawupload/client/src/api/client.ts), [CinemaScreen.tsx](file:///home/sarakb/projects/clawupload/client/src/screens/CinemaScreen.tsx), [cli/main.py](file:///home/sarakb/projects/clawupload/app/cli/main.py)
- Add `GET /v1/movie/estimate` (returns itemized `MovieCostEstimate` live before you hit Start!).
- Update `CinemaScreen.tsx`:
  - Add **`movie_pilot_90s` ("90s Pilot Test")** option + 1-click Pilot button.
  - Add **hybrid / all_video** selector + live **projected `\$` cost banner** (warns red + blocks Start when over `max_movie_cost_usd`).
  - Show `spend_usd` and any `lipsync_pending` / `voice_timbre_warning` badges on Movie Run rows.
- Update `app/cli/main.py`: add `movie estimate` subcommand and `--render-mode` flag on `run --pipeline movie`.

---

### Component 5 — End-to-End Run Tracing, Decision Audit Log & Model I/O Viewer (All 3 Verticals)

Today ClawUpload only writes a single flat text file (`logs/app.log`, unstructured, no `run_id`, no routing reasons, no model I/O, no token/cost tracking). Add lightweight, **zero-infra, secret-free** structured tracing covering **Shorts, Long-form, AND Movies**:

#### [NEW] [run_trace.py](file:///home/sarakb/projects/clawupload/app/services/observability/run_trace.py)
- Uses Python `contextvars` (`bind_run_trace(run_id, pipeline, channel, universe_id=None)`) so every service call records into the active run automatically — **without rewriting Shorts/Long control flow**.
- Writes append-only JSONL events to `output/traces/<pipeline>/<run_id>/events.jsonl` (atomic line append + thread lock; safe in subprocess workers via `CLAWUPLOAD_RUN_ID` / `CLAWUPLOAD_TRACE_DIR` env passthrough).
- **Event types recorded for every run:**
  - `run_start` / `run_end`: `run_id`, `pipeline`, `channel`, `universe_id`, non-secret config snapshot (active routes, budget mode, models), duration ms, final status, summary totals (`cache_hits`, `colab_calls`, `openrouter_calls`, `gtts_calls`, `total_estimated_usd`, `errors`).
  - `route_decision`: `task_type`, `scene_index`, `chosen_backend` (`cache | colab_hub | openrouter | gtts | placeholder | musetalk`), **exact `reason`** (e.g. `cache_hit`, `route_toggle_off`, `hub_offline`, `tpu_defer_to_t4`, `free_t4_clips_disabled`, `lipsync_failover_720p`, `budget_cap_exceeded`).
  - `model_io`: `provider`, `model`, `prompt_sha256`, bounded `prompt_preview` (2,000 chars; full prompt saved to `artifacts/<seq>_prompt.txt` only if `CLAWUPLOAD_TRACE_FULL_PROMPTS=1`), non-secret `params`, `response_preview`, `output_path`, `output_bytes`, `latency_ms`, `tokens_in`, `tokens_out`, `estimated_usd` (or actual OpenRouter `usage.cost` when returned), `http_status`, `status` (`ok | retry | error | timeout`), `error_category`.
  - `frame_chain` / `lipsync`: `shot_index`, `location_id`, `anchor_source` (`prev_last_frame | keyframe`), `lipsync_provider`, `voice_timbre_warning`.
  - `spend_gate`: `shot_index`, `estimated_usd`, `spent_so_far_usd`, `cap_usd`, `decision` (`allow | block`).
- **Strict Redaction Guard (hard invariant):** scrubs `Bearer ...`, `sk-or-...`, keys containing `API_KEY|TOKEN|SECRET|PASSWORD`, and replaces base64 data URLs with `<base64:<mime>:<size>>` so trace files stay tiny (KB, never GB) and secret-free.
- **Auto-instrumented shared seams:** `ComputeHubClient.request_and_wait()`, `llm_hook.py`, `script_writer.py`, `llm_orchestrator.py`, `image_generator.py`, `openrouter_video_generator.py`, `video_models_probe.py`, `voice_generator.py`, `dialogue_audio.py`, `lipsync_router.py`, `cost_estimator.py`, `director.py`, `control_api/run_worker.py` (and binds `run_id` inside `shorts_pipeline` / `long_video_pipeline` cleanly via thin context manager wrapper, preserving pipeline control flow!).

#### [MODIFY] [main.py](file:///home/sarakb/projects/clawupload/app/control_api/main.py), [cli/main.py](file:///home/sarakb/projects/clawupload/app/cli/main.py), [client.ts](file:///home/sarakb/projects/clawupload/client/src/api/client.ts), [CinemaScreen.tsx](file:///home/sarakb/projects/clawupload/client/src/screens/CinemaScreen.tsx), [StatusScreen.tsx](file:///home/sarakb/projects/clawupload/client/src/screens/StatusScreen.tsx)
- API: **`GET /v1/runs/{run_id}/trace`** (bearer-protected; returns summary totals + structured event list; optional `?event_type=` filter).
- CLI: **`studio runs trace --run-id <id>`** (formatted timeline showing stage, backend, reason, model, latency, `\$`, errors) and **`studio runs list`**.
- PWA UI: Clean expandable **"Decision & Model Trace"** timeline drawer on Run / Movie Run detail views (route chips, reason badges, model name, latency, `\$`, expandable prompt/response preview — no raw JSON dump!).
- Retention: optional `CLAWUPLOAD_TRACE_RETENTION_DAYS` (default `30` days) documented in `COMPUTE_HUB_GUIDE.md`.

---

### Component 6 — Governance, Sensor, Docs & Diagrams

- **[MODIFY] [compute_hub_fitness.py](file:///home/sarakb/projects/clawupload/harness/sensors/compute_hub_fitness.py):** assert `musetalk_lipsync` handler present in `gpu_hub_worker.ipynb`, zero `NotImplementedError`, and `movie_render_modes` invariant in `phases.json`.
- **[MODIFY] [phases.json](file:///home/sarakb/projects/clawupload/harness/state/phases.json), [AGENTS.md](file:///home/sarakb/projects/clawupload/AGENTS.md), [CAPABILITY_PAIRING.md](file:///home/sarakb/projects/clawupload/harness/state/CAPABILITY_PAIRING.md), [movie_engine.md](file:///home/sarakb/projects/clawupload/docs/movie_engine.md), [COMPUTE_HUB_GUIDE.md](file:///home/sarakb/projects/clawupload/docs/COMPUTE_HUB_GUIDE.md), [sync_diagrams.py](file:///home/sarakb/projects/clawupload/scripts/sync_diagrams.py)** (update `movie_pipeline_flow.svg` with I2V chaining, `MuseTalk` / native lip-sync failover, and `\$20` spend cap!).

---

## Verification Plan

### Automated Tests (TDD First)
1. `tests/test_cinema_canon/test_cost_estimator.py`: verifies `seedance-1-5-pro` (`$0.01153/s`), 5.5% deposit fee, 11-min `660s` movie ≈ `$8.03` (1×), `MovieSpendLedger` hard cap enforcement & atomic write.
2. `tests/test_cinema_canon/test_i2v_and_chaining.py`: verifies `frame_images[first_frame]` base64 payload, no mixed `input_references` when unsupported, `I2VRejectedError` pause on HTTP `400` in `all_video` mode (no silent T2V!), dynamic model resolution from `StudioState`, FFmpeg `extract_last_frame()` chaining across same `location_id`.
3. `tests/test_cinema_canon/test_lipsync_router.py`: skips wide shots, uses Free `T4` `MuseTalk` (\$0) when online, auto-reroutes to `happywan` (480p) or `gemini-omni-1.2-flash` (720p) when `T4` offline, stops at `lipsync_pending` if over `\$20` cap, records `voice_timbre_warning`.
4. `tests/test_compute_hub/test_worker_notebook.py`: asserts `musetalk_lipsync` handler + `release_vram()` + AST validity.
5. `tests/test_observability/test_run_trace.py`: asserts JSONL emission for `route_decision` / `model_io` / `spend_gate`, `contextvars` propagation across Shorts/Long/Movie calls, strict secret + base64 redaction, `GET /v1/runs/{run_id}/trace` (401 without bearer, 200 redacted), and CLI `runs trace`.
6. `bash harness/verify.sh` (Ruff, MyPy, `tsc`, all 8 sensors, full pytest, CLI smoke) + `cd client && npm run build` + `docker compose config --quiet` + SVG XML & visual screenshot check of `movie_pipeline_flow.svg`.

### Manual Verification (After Build)
1. Open **Cinema** UI → confirm `90s Pilot Test` preset displays live projected `\$` cost (`~\$1.50–\$3.00`) and blocks if `max_movie_cost_usd` is lowered to `\$0.50`.
2. Flip `compute_hub.route.lipsync` ON/OFF in **More → Config** and verify `GET /v1/compute-hub/status` updates immediately.
3. Run one **real 90s 2-character Pilot** once you load OpenRouter credits + Free Colab `T4` (`MuseTalk` + `Qwen3-TTS`) — verify character continuity, lip-sync, voice match, and actual spend inside `spend_ledger.json` **before** running a full 11-min movie!
