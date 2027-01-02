# Master Plan: Unified Routing, Cinema Look/DoP Orchestration, Provider-Aware Cost Gate & Director Re-Edit Loop

## Goal Description

Unifies four intertwined gaps into one coherent, wallet-safe architecture on `runpod-compute-plane` — **fully testable locally at \$0** via `LocalMailbox` + FFmpeg + mocked LLM/Vision calls before renting a GPU:

1. **Accurate RunPod GPU profiles (`rtx_5090` + `480p`/`720p` split):** Adds `rtx_5090` (32 GB Spot/Community — faster *and* cheaper than `L40S` for `Wan 2.2 14B FP8` 4-step) and splits `sec_per_5s_clip` into `480p` vs. `720p` benchmarks inside [profiles.yaml](file:///home/sarakb/projects/clawupload/config/runpod/profiles.yaml) and [batch_planner.py](file:///home/sarakb/projects/clawupload/app/services/runpod/batch_planner.py).
2. **One roof for all settings (`Compute & Routing`):** Collapses ~60 overlapping keys across 8+ groups (`compute_provider`, `cinema.visual_backend`, `cinema.continuity_mode`, `compute_hub.route.*`, duplicate `voice.provider` / `compute_hub.tts_engine`, two cost caps) into **1 preset picker** (`budget_batch_runpod` | `api_only_openrouter` | `free_colab` | `custom`), **1 task routing table** (`compute.routes.<task>` with primary + fallback), and **4 clean Settings tabs** — compiled down to legacy fields inside `effective_config.py` so zero existing pipeline code breaks.
3. **Real Cinema orchestration (Look Bible → Screenwriter → Scene State Ledger → DoP → Continuity → Prompt Compiler):** Upgrades movies from *"1 flat medium shot per scene"* into structured multi-shot filmmaking (`ELS/WS/MS/MCU/CU/ECU/OTS/INSERT`, lens mm, angle, 180° blocking/eyeline, lighting temp, LUT/grade, `time_of_day`, weather, held props, wet/injured wardrobe persistence, sound/music cues), deterministically compiled into ComfyUI positive + negative prompts (`\$0` Python) — zero changes to **Shorts** or **Long**.
4. **Provider-aware `cost_gate` + bounded outer Director Critic & surgical re-edit loop + RunPod producer bridge:** Fixes the bug where [crew_graph.py](file:///home/sarakb/projects/clawupload/app/services/production_harness/crew_graph.py#L185-L195) and [director.py](file:///home/sarakb/projects/clawupload/app/services/production_harness/director.py#L392-L417) wrongly block RunPod movies using OpenRouter API rates; fixes [movie_assembler.py](file:///home/sarakb/projects/clawupload/app/services/cinema/movie_assembler.py#L283-L293) so existing `scene_XXX.mp4` clips are cached; wraps the deterministic renderer in a checkpointed outer LangGraph review loop (`render → critic while GPU OFF → $0 FFmpeg fixes + dirty_shots ComfyUI repairs → re-assemble`); and adds the `R2Mailbox`/`LocalMailbox` producer bridge + configurable `runpod.worker_image`.

---

## Architecture Overview

```mermaid
flowchart TB
  subgraph CFG["Unified Config Roof (4 Settings Tabs)"]
    PR["Preset: Budget Batch (RunPod) | API Only | Free Colab | Custom"]
    RT["compute.routes.&lt;task&gt; (1 primary + 1 fallback per task)\nllm · critic · image · video · voice · lipsync · transcribe · repair"]
    SHIM["effective_config.py Compatibility Compiler\nmaps unified routes -> legacy flags (zero breaking changes)"]
    PR --> RT --> SHIM
  end

  subgraph PRE["Phase A: Pre-Production (CPU, GPU OFF $0/hr)"]
    LB["Look & Sound Bible (universe.yaml + episode_theme)"]
    SW["Screenwriter (story, dialogue, location, state changes)"]
    SL["Scene State Ledger (time, weather, props, wardrobe, 180° side)"]
    DP["DoP / Cinematographer (scene -> 2–4 shots, lens, angle, lighting, audio cue)"]
    CS["Upgraded Continuity Supervisor (time jumps, teleports, 180° flips, shot monotony)"]
    PC["Deterministic Prompt Compiler ($0 Python -> pos/neg prompts + FFmpeg spec)"]
    CG["Provider-Aware cost_gate (RunPod batch_plan vs OpenRouter vs Colab failover)"]
    GA["Human Gate A (Story & Budget Approval)"]
    LB --> SW --> SL --> DP --> CS --> PC --> CG --> GA
  end

  subgraph REN["Phase B: Deterministic Render (Cache-Safe)"]
    BR["RunPod Producer Bridge (R2Mailbox / LocalMailbox)\n• Enqueues only dirty_shots (Skip done / cached PNG+MP4)"]
    EX["RunPod Ephemeral GPU / Colab / OpenRouter\nStage-batched: stills -> TTS -> clips -> lipsync -> whisper -> repairs"]
    FF["FFmpeg Local Assembly ($0)\nUniform LUT/grade · J/L cuts · ambient/music duck · final_vN.mp4 + timeline_map.json"]
    BR --> EX --> FF
  end

  subgraph REV["Phase C: Outer Agentic Director Loop (CPU + Vision LLM, GPU OFF $0/hr)"]
    CR["Director Critic\nGrades frames + timestamps + audio vs DoP shot contract\nEmits strict edit_notes_vN.json"]
    PL{"issues left &\npass < max_review_passes\n& within $ cap?"}
    EP["Edit Planner (Deterministic Split)\n• $0 FFmpeg fixes: trim, audio_slip, grade, static_cam\n• GPU repairs: comfy_inpaint, ipadapter, controlnet, upscale, rife"]
    RG["Human Repair Gate (auto_reedit_gpu=false default)"]
    CR --> PL
    PL -->|"Yes"| EP
    EP -->|"FFmpeg-only"| FF
    EP -->|"GPU repairs"| RG --> BR
  end

  SHIM -.-> PRE
  SHIM -.-> REN
  SHIM -.-> REV
  GA --> BR
  PL -->|"Pass / Cap hit"| DONE["Final Approval & Upload Ready"]
```

---

## User Review Required

> [!IMPORTANT]
> **Wallet-safety & UX defaults:**
> - `compute.preset`: `"budget_batch_runpod"` (Text & Critic → `openrouter`; Image, Video, Voice, Lip-Sync, Transcribe, Repair → `runpod`; `FFmpeg` → `local`).
> - `runpod.auto_launch_pod: false`, `runpod.storage_mode: "ephemeral"`, `runpod.max_session_usd: 5.0`.
> - `cinema.auto_reedit_gpu: false` (applies `\$0` FFmpeg fixes immediately, pauses at **Approve Repair Batch** before booting RunPod for dirty-shot ComfyUI repairs).
> - `cinema.draft_resolution: "480p"` (drafts render ~2× cheaper & faster; optional `comfy_upscale` / `rife_interpolate` runs only once after edits pass).
> - `cinema.max_review_passes: 2` (hard cap preventing infinite loops).

> [!IMPORTANT]
> **Backward compatibility guaranteed:** Existing `universes/*/universe.yaml` files without the new Look Bible / physical-profile fields load cleanly using safe empty defaults; existing `StudioState` keys stay accepted through the compatibility compiler; **Shorts** and **Long** pipelines remain 100% deterministic and untouched.

> [!WARNING]
> **Live deployment boundary (not performed in this pass):** Building/pushing the RunPod Docker image (`cu128+` PyTorch for `RTX 5090` / Blackwell + `ComfyUI` + `SageAttention` + `qwen-tts` + `MuseTalk`), exporting/verifying exact ComfyUI node graphs against downloaded weights, and running the `~\$0.30` live smoke test happen when you plug in `RUNPOD_API_KEY` and free Cloudflare R2 creds. Everything in this plan runs and passes locally at **\$0**.

---

## Proposed Changes (Dependency Order)

### Pillar 1 — RunPod GPU Profiles (`rtx_5090` + `480p`/`720p` Split)

#### [MODIFY] [profiles.yaml](file:///home/sarakb/projects/clawupload/config/runpod/profiles.yaml)
- Add `rtx_5090` (32 GB VRAM, `spot_hourly_usd: 0.69`, `ondemand_hourly_usd: 1.39`, `sec_per_5s_clip_480p: 32.0`, `sec_per_5s_clip_720p: 116.0`, recommended for Blackwell `cu128+`).
- Split clip timing keys across all GPUs into `sec_per_5s_clip_480p` and `sec_per_5s_clip_720p` based on real Wan 2.2 14B 4-step LightX2V benchmarks:
  - `rtx_4090`: `480p: 43s`, `720p: 159s` (`\$0.34/hr` Spot)
  - `rtx_5090`: `480p: 32s`, `720p: 116s` (`\$0.69/hr` Spot)
  - `l40s`: `480p: 40s`, `720p: 143s` (`\$0.79/hr` Spot)
  - `h100_80gb`: `480p: 20s`, `720p: 74s` (`\$1.99/hr` Spot)
- Update `gpu_preference_orders`: `auto_value: [rtx_5090, rtx_4090, l40s, h100_80gb]`, `fastest: [h100_80gb, rtx_5090, l40s, rtx_4090]`, `cheapest: [rtx_4090, rtx_5090, l40s, h100_80gb]`.
- Add repair/mastering stage order & comparison rates: `comfy_inpaint`, `comfy_ipadapter`, `comfy_controlnet`, `comfy_upscale`, `rife_interpolate`.
- Keep `default_image` safe for `cu124` until deployment; document `cu128+` requirement for `rtx_5090` in comments and `docs/RUNPOD_SETUP_AND_SAVINGS.md`.

#### [MODIFY] [batch_planner.py](file:///home/sarakb/projects/clawupload/app/services/runpod/batch_planner.py) & [api_client.py](file:///home/sarakb/projects/clawupload/app/services/runpod/api_client.py)
- Accept `resolution: str = "480p"` in `build_batch_plan(...)` and select `sec_per_5s_clip_{480p|720p}` (falling back to legacy `sec_per_5s_clip`).
- Add `resolution` field to `BatchPlan` and keep `sort_jobs_by_stage(...)` handling all 5 new repair/mastering tasks.

#### [MODIFY] [state.py](file:///home/sarakb/projects/clawupload/app/core/state.py)
Add unified defaults + safe extensions:
```python
"compute": {
    "preset": "budget_batch_runpod",  # budget_batch_runpod | api_only_openrouter | free_colab | custom
    "routes": {
        "llm":        {"primary": "openrouter", "fallback": "none"},
        "critic":     {"primary": "openrouter", "fallback": "local"},
        "image":      {"primary": "runpod",     "fallback": "openrouter"},
        "video":      {"primary": "runpod",     "fallback": "openrouter"},
        "voice":      {"primary": "runpod",     "fallback": "openrouter"},
        "lipsync":    {"primary": "runpod",     "fallback": "openrouter"},
        "transcribe": {"primary": "runpod",     "fallback": "local"},
        "repair":     {"primary": "runpod",     "fallback": "none"},
    },
},
"cinema": {
    ...,
    "max_review_passes": 2,
    "critic_model": "",
    "auto_reedit_gpu": False,
    "draft_resolution": "480p",
    "enable_final_upscale": False,
},
"runpod": {
    ...,
    "worker_image": "",
},
```

---

### Pillar 2 — Unified `Compute & Routing` Config Roof & 4-Tab Settings UI

#### [NEW] [routing_presets.py](file:///home/sarakb/projects/clawupload/app/services/control_plane/routing_presets.py)
Single source of truth for presets and task-route compilation:
- `PRESETS`: `budget_batch_runpod`, `api_only_openrouter`, `free_colab`.
- `TASK_ORDER`: `["llm", "critic", "image", "video", "voice", "lipsync", "transcribe", "repair"]` with human labels, valid primary/fallback providers, and model hints.
- `compile_effective_routing(raw_state) -> dict[str, Any]`:
  - Resolves `preset` (or per-row overrides when `preset == "custom"`), honoring env overrides (`CLAWUPLOAD_COMPUTE_PROVIDER`, `COLAB_HUB_ROUTE_*`, `CLAWUPLOAD_VOICE_PROVIDER`, etc.).
  - Outputs legacy-compatible derived fields (`compute_provider`, `compute_hub.route.*`, `cinema.visual_backend`, `cinema.continuity_mode`, `voice.provider`) so existing callers stay in sync without double-editing!

#### [MODIFY] [effective_config.py](file:///home/sarakb/projects/clawupload/app/services/control_plane/effective_config.py) & [setup_status.py](file:///home/sarakb/projects/clawupload/app/services/control_plane/setup_status.py)
- Add `compute.preset`, `compute.routes.*`, `cinema.max_review_passes`, `cinema.critic_model`, `cinema.auto_reedit_gpu`, `cinema.draft_resolution`, `cinema.enable_final_upscale`, `runpod.worker_image` to `CONFIG_ALLOWLIST`, `GLOBAL_CONFIG_KEYS`, and `ENV_OVERRIDE_MAP`.
- Reorganize `CONFIG_FIELDS` `"group"` labels into **4 clear tabs**:
  1. **`Compute & Routing`** *(preset, routing summary, GPU choice, active spend cap; low-level timeouts/URLs/disk GB/worker_image flagged `"advanced": True`)*
  2. **`Voice & Audio`** *(creative knobs only: language, speed, speaker WAV, OpenRouter voice ID, music on/off, music track — read-only badge linking back to `Compute & Routing` for engine choice)*
  3. **`Content Defaults`** *(Shorts, Long-form, Cinema render/draft/review/approval settings, plus Playlists tab)*
  4. **`Uploads & Safety`** *(pause uploads, dry run, max uploads/run)*

#### [NEW] [ComputeRoutingPanel.tsx](file:///home/sarakb/projects/clawupload/client/src/components/ComputeRoutingPanel.tsx)
Compact token-styled panel mounted inside `Compute & Routing`:
- 4 preset buttons (`Budget Batch (RunPod)`, `API Only (OpenRouter)`, `Free Colab`, `Custom`) with 1-line cost/speed subtitle.
- Clean 8-row matrix (`Task | Primary | Active Model / Engine | Fallback`), read-only summary when a preset is active and editable dropdowns in `Custom`.
- Collapsed `<details>` **Advanced Infrastructure** drawer for `advanced: true` fields (`idle_timeout_sec`, `max_session_minutes`, `container_disk_gb`, `worker_image`, `hub_dir`, `heartbeat_stale_sec`, `redis_url`, `comfyui_base_url`).

#### [MODIFY] [ConfigScreen.tsx](file:///home/sarakb/projects/clawupload/client/src/screens/ConfigScreen.tsx) & [client.ts](file:///home/sarakb/projects/clawupload/client/src/api/client.ts)
- Order category tabs cleanly (`Compute & Routing`, `Voice & Audio`, `Content Defaults`, `Uploads & Safety`, `Playlists`).
- Mount `ComputeRoutingPanel` at the top of `Compute & Routing` and show a read-only *"Engine controlled by Compute & Routing → Voice"* strip on `Voice & Audio`.
- Zero raw hex/rgb/rgba, zero inline `style={{}}`, strict 4px spacing tokens.

---

### Pillar 3 — Cinema Look Bible, Scene State Ledger, DoP Coverage & Prompt Compiler

#### [MODIFY] [schema.py](file:///home/sarakb/projects/clawupload/app/services/universe/schema.py) & [registry.py](file:///home/sarakb/projects/clawupload/app/services/universe/registry.py)
Extend universe dataclasses strictly with optional backward-compatible fields (safe defaults so existing YAML files keep passing `canon_yaml_fitness.py`):
- `VisualLookBible` dataclass on `UniverseBible.visual_look`: `color_palette: dict[str, str]`, `grade_lut: str`, `lens_kit: list[str]`, `lighting_philosophy: str`, `contrast_key: str`, `film_texture: str`, `negative_prompt: str`, `theme_tone: str`.
- `SoundBible` dataclass on `UniverseBible.sound_bible`: `music_arc: dict[str, str]`, `default_ambient_db: float`.
- `LocationSheet` additions: `ambient_sfx: str = ""`, `geography_notes: str = ""`.
- `CharacterSheet` additions: `physical_profile: str = ""`, `signature_props: list[str] = field(default_factory=list)`, `default_body_language: str = ""`.

#### [NEW] [scene_state.py](file:///home/sarakb/projects/clawupload/app/services/cinema/scene_state.py)
Deterministic **`scene_state_ledger.json`** builder carrying persistent continuity across scenes:
- `SceneState`: `scene_index`, `location_id`, `time_of_day`, `weather`, `wardrobe_condition: dict[str, str]` (e.g. `{"maya": "rain-soaked"}`), `injuries: dict[str, str]`, `props_held: dict[str, list[str]]`, `screen_sides: dict[str, str]` (`"left" | "right"` for the 180° rule).
- `build_scene_state_ledger(beat_sheet, locations, characters) -> list[dict[str, Any]]`.

#### [MODIFY] [shot_planner.py](file:///home/sarakb/projects/clawupload/app/services/cinema/shot_planner.py) & [prompts.yaml](file:///home/sarakb/projects/clawupload/app/configs/prompts.yaml)
- Upgrade `cinema_cinematography` prompt in `prompts.yaml` (currently a 2-line unused stub) into the **DoP / Cinematographer department prompt** producing 1–3 shots per scene (or deterministic coverage fallback when offline):
  - `shot_size` (`ELS | WS | MS | MCU | CU | ECU | OTS | INSERT`)
  - `camera_angle` (`eye_level | low | high | dutch | birds_eye`)
  - `lens_mm` (`24 | 35 | 50 | 85`), `depth_of_field` (`deep | shallow`)
  - `camera_movement` (default `static`), `blocking`, `eyeline` (`screen_left | screen_right | camera`)
  - `key_light_side`, `color_temp_k`, `time_of_day`
  - `transition_out` (`cut | j_cut | l_cut | match_cut | dissolve | smash_cut`)
  - `audio_cue` (`ambient_bed`, `music_intensity`, `sfx`).
- Add `expand_shots_with_dop(budget, beat_sheet, *, visual_look=None, state_ledger=None, dop_fn=None) -> dict` while keeping `build_shot_list(budget, beat_sheet)` signature 100% compatible.

#### [NEW] [prompt_compiler.py](file:///home/sarakb/projects/clawupload/app/services/cinema/prompt_compiler.py)
Pure Python, **\$0 LLM** deterministic prompt assembler:
- `compile_shot_prompt(*, shot, scene, look_bible, location, character, outfit_desc, scene_state) -> CompiledPrompt(positive, negative, ffmpeg_grade_hint)`.
- Ensures the LLM never "forgets" `immutable_traits`, active `outfit`, `wardrobe_condition`, `props_held`, `LocationSheet` traits + `time_of_day_variants`, `color_palette`, `lens_mm`, or `negative_prompt`.

#### [MODIFY] [continuity_supervisor.py](file:///home/sarakb/projects/clawupload/app/services/cinema/continuity_supervisor.py)
Add real cinematography warnings (non-breaking warnings unless structural error):
- Sudden `time_of_day` jump within the same `location_id` without a transition.
- Unexplained `location_id` teleport between consecutive scenes.
- 180° screen-direction / eyeline flip between alternating dialogue shots in the same scene.
- Shot-size monotony (3+ consecutive identical `shot_size`, e.g., flat `MS → MS → MS`).
- Dropped persistent props or wardrobe conditions.

---

### Pillar 4 — Provider-Aware `cost_gate`, Outer Director Critic Loop & RunPod Producer Bridge

#### [NEW] [provider_cost_gate.py](file:///home/sarakb/projects/clawupload/app/services/cinema/provider_cost_gate.py)
Single source of truth used by both `crew_graph.py` and `director.py`:
- Evaluates against active `compute.routes` / `compute_provider` (using `build_batch_plan(..., resolution=draft_res)` for `runpod` vs. `runpod.max_session_usd`, `estimate_movie_cost()` for `openrouter` vs. `cinema.max_movie_cost_usd`, and failover-only cost for `colab_hub`).
- Supports exact `repair_jobs` list for post-critic GPU repair pass gating.

#### [NEW] [edit_notes.py](file:///home/sarakb/projects/clawupload/app/services/cinema/edit_notes.py), [director_critic.py](file:///home/sarakb/projects/clawupload/app/services/cinema/director_critic.py) & [ffmpeg_patcher.py](file:///home/sarakb/projects/clawupload/app/services/cinema/ffmpeg_patcher.py)
- **`edit_notes.py`:** Typed `EditNote` / `EditPlan` schema (`edit_notes_v{pass}.json`) + `build_timeline_map(shot_list, clip_paths, fps=24.0)` → `timeline_map.json`.
- **`director_critic.py`:** Extracts start/mid/end JPEG frames + audio/silence diagnostics on CPU; calls OpenRouter multimodal (`cinema.critic_model` → `cinema.script_model` → `google/gemini-3.1-flash-lite`) or injected `critic_fn` grading each shot **against its DoP contract** (`shot_size`, `eyeline`, `lighting`, `wardrobe_condition`, `lipsync`); deterministic rule-based fallback offline.
- **`ffmpeg_patcher.py`:** Applies `\$0` CPU fixes (`trim_head`, `trim_tail`, `audio_slip`, `color_grade` LUT/eq) atomically to `scene_XXX_patched.mp4` without clobbering originals.

#### [MODIFY] [movie_assembler.py](file:///home/sarakb/projects/clawupload/app/services/cinema/movie_assembler.py)
- Add opt-in `dirty_shots: set[int] | None = None`, `shot_overrides: dict[int, dict] | None = None`, `look_bible=None`, `output_filename="final.mp4"`.
- **Fix clip cache bug (line 283):** skip `generate_clip()` when `scene_XXX.mp4` exists AND `scene.index not in dirty_shots` (keeping `produced_clip` set for last-frame chaining into the next shot!).
- Route positive/negative prompts through `prompt_compiler.py` when `look_bible` / `scene_state` data is present; write `timeline_map.json`.

#### [NEW] [review_loop.py](file:///home/sarakb/projects/clawupload/app/services/production_harness/review_loop.py)
Bounded outer LangGraph `StateGraph` + `SqliteSaver` (`output/cinema_graph.db`, thread `{run_id}:review`):
- `critic` → `route_after_critic` → (`END` if `pass` or `pass_index >= max_review_passes`) → `split_edits` → `apply_cpu_patches` → `gpu_cost_gate` → (`human_repair_approval` `interrupt()` if `not auto_reedit_gpu and gpu_notes`) → `rerender_dirty_shots` → `reassemble` → back to `critic`.
- Logs every pass/decision to `output/traces/movie/<run_id>/events.jsonl`.

#### [MODIFY] [crew_graph.py](file:///home/sarakb/projects/clawupload/app/services/production_harness/crew_graph.py) & [director.py](file:///home/sarakb/projects/clawupload/app/services/production_harness/director.py)
- Switch both `cost_gate` sites to `evaluate_movie_cost_gate(...)`.
- Wire `scene_state_ledger.json`, `expand_shots_with_dop(...)`, `run_director_review()`, and `resume_after_repair_approval()` in `director.py`.

#### [NEW] [producer_bridge.py](file:///home/sarakb/projects/clawupload/app/services/runpod/producer_bridge.py) & [MODIFY] [watchdog.py](file:///home/sarakb/projects/clawupload/app/services/runpod/watchdog.py), [runpod_worker.py](file:///home/sarakb/projects/clawupload/docker/runpod_worker/runpod_worker.py), [cli/main.py](file:///home/sarakb/projects/clawupload/app/cli/main.py), [control_api/main.py](file:///home/sarakb/projects/clawupload/app/control_api/main.py)
- `producer_bridge.py`: `enqueue_movie_batch(..., dirty_shots=None, edit_notes=None, resolution="480p")` + `sync_movie_outputs(...)` directly into `temp/movies/<run_id>/images|clips|voice_turns` (zero secrets verified via `_assert_no_secrets`).
- `watchdog.py`: honors `runpod.worker_image` → `CLAWUPLOAD_RUNPOD_WORKER_IMAGE` → `profiles.yaml default_image`.
- `runpod_worker.py`: extends `STAGE_ORDER` with `comfy_inpaint`, `comfy_ipadapter`, `comfy_controlnet`, `comfy_upscale`, `rife_interpolate` and adds injectable `COMFYUI_BASE_URL` HTTP dispatch helper.
- CLI: `runpod enqueue`, `runpod sync --universe <U> --run-id <id>`, `movie review`, `movie approve-repair`.
- Control API: `POST /v1/movie/runs/{u}/{id}/review`, `POST /v1/movie/runs/{u}/{id}/approve-repair`, `GET /v1/movie/runs/{u}/{id}/edit-notes`, `POST /v1/runpod/enqueue`.

#### [MODIFY] [MovieRunsTab.tsx](file:///home/sarakb/projects/clawupload/client/src/components/cinema/MovieRunsTab.tsx) & [phases.json](file:///home/sarakb/projects/clawupload/harness/state/phases.json)
- Show **Provider-Aware Cost Gate** badge (`RunPod: \$2.95 / \$5.00` · `OpenRouter equiv: \$104 · saved 97%`) and **Director Review & Re-Edit** card (`Pass 1/2`, `\$0` FFmpeg fixes vs. GPU ComfyUI repair notes pinned to exact shot/timestamp/frame, **Run Director Review (GPU OFF)**, **Approve Repair Batch**, **Reject Repair**).
- Update stale `product_invariants.movie_render_modes.primary_video_model` in `phases.json` from `"bytedance/seedance-1-5-pro"` to `"bytedance/seedance-2.5-flash"`.

---

## Verification Plan

### Automated Tests (TDD — written before implementation)
1. **`tests/test_control_plane/test_routing_presets.py`** [NEW] — presets compile cleanly onto legacy flags; env overrides still win; 4-tab `setup_status` groups contain no duplicates.
2. **`tests/test_cinema_canon/test_cinema_orchestration.py`** [NEW] — backward-compat YAML load for `VisualLookBible`/`SoundBible`/`CharacterSheet`/`LocationSheet`; `build_scene_state_ledger()` persistence; `expand_shots_with_dop()` multi-shot coverage; `compile_shot_prompt()` positive/negative lock; upgraded `continuity_supervisor` flags time jump, teleport, 180° flip, and shot-size monotony.
3. **`tests/test_cinema_canon/test_provider_cost_gate.py`** [NEW] — `rtx_5090` `480p`/`720p` rates; 11-min `all_video` blocked on OpenRouter (`\$20` cap) but allowed on RunPod (`\$5` cap at `480p`); over-cap RunPod batch blocked; both `crew_graph.py` and `director.py` use `evaluate_movie_cost_gate`.
4. **`tests/test_cinema_canon/test_edit_notes_and_critic.py`** [NEW] — exact `timeline_map.json` frame/second ranges; `edit_notes.json` validation & offline rule-based fallback; `apply_cpu_edit_notes()` FFmpeg trim/slip/grade safety.
5. **`tests/test_cinema_canon/test_selective_rerender.py`** [NEW] — `compose_movie_mp4()` caches both `scene_XXX.png` AND `scene_XXX.mp4`; regenerates *only* `dirty_shots` while keeping last-frame chaining intact.
6. **`tests/test_cinema_canon/test_review_loop.py`** [NEW] — outer LangGraph SQLite checkpoint, `\$0` FFmpeg pass, `interrupt()` when `auto_reedit_gpu=false`, hard stop at `max_review_passes=2`.
7. **`tests/test_runpod/test_producer_bridge.py`** [NEW] — full offline `LocalMailbox` round-trip (draft → mock done → sync → critic flags shot #2 → `--dirty-only` `comfy_ipadapter` enqueue → zero secrets in manifests); `watchdog.py` `worker_image` override.
8. **`tests/test_control_api/test_review_and_repair_routes.py`** [NEW] — auth-protected `/review`, `/approve-repair`, `/edit-notes`, `/v1/runpod/enqueue`.

### Verification Commands
```bash
PYTHONPATH=app venv/bin/pytest tests/ -q
npm --prefix client run build
bash harness/verify.sh
```
- Confirm Ruff clean, MyPy clean, client `tsc` clean, all 9 fitness sensors green (including `architecture_fitness`, `token_fitness`, `canon_yaml_fitness`, `runpod_safety_fitness`), all PyTest tests passing, and `output/clawupload_studio.db` still clean (`0` catalog rows).

### Manual Verification (Zero Spend)
1. Launch Control API locally, open **Settings** → verify **4 clean tabs** (`Compute & Routing`, `Voice & Audio`, `Content Defaults`, `Uploads & Safety`) with `ComputeRoutingPanel` presets & collapsed **Advanced** drawer.
2. Create/open a Cinema run → confirm `scene_state_ledger.json`, multi-shot `shot_list.json`, and **Provider-Aware Cost Gate** badge (`runpod` cap instead of OpenRouter block).
3. Click **Run Director Review (GPU OFF)** → confirm `edit_notes_v1.json` + `timeline_map.json` + **Approve Repair Batch** gate.
4. Run `./run.sh runpod enqueue --universe <U> --run-id <id> --dirty-only` → verify only flagged repair jobs enter `compute_hub/jobs/pending/` with zero secrets.
