# ClawUpload Agent Operational Manual (AGENTS.md)

Welcome, Agent. This manual governs all operations, contributions, and validations performed by AI agents in the ClawUpload codebase. Always adhere strictly to these principles to maintain system robustness, architectural boundary separation, and visual excellence under a zero-touch policy.

### Documentation and phase truth

| Priority | File | Use |
|----------|------|-----|
| 1 | `harness/state/phases.json` | What to build next; `partial` phases use `acceptance_met` / `acceptance_remaining` |
| 2 | `harness/state/PLAN_INDEX.md` | How to read `.cursor/plans/*` without contradictory YAML todos |
| 2b | `harness/state/AGENT_ROUTING.md` | Custom studio doc map; no vendor skill packs in `app/` |
| 2c | `docs/ARCHITECTURE.md` | Vertical map: pipelines, reuse indexes, `studio_media` spine |
| 2d | `harness/state/CONTROL_PLANE_UI.md` | Studio remote IA and PWA screen contracts |
| 3 | `docs/OPERATIONS_MANUAL.md` | Operator commands and recipes |
| 4 | `docs/movie_engine.md`, `docs/studio_catalog_schema.md` | Cinema/catalog boundaries |

**Tracks:** `phone_remote` (P1+ north star) and `cinema_studio` (M0–M7, parallel). P1 does **not** depend on cinema phase completion.

---

## 1. Zero-Touch Policy
* **Core Rule**: You are prohibited from editing any existing content generator, video assembler, renderer, CLI wrapper, or orchestration file inside `app/` or `scripts/`, unless explicitly requested.
* **Harness Isolation**: All verification scripts, compliance sensors, execution states, and audit trails must reside exclusively inside the `harness/` and `.cursor/` directories.
* **Custom studio**: Do not install third-party marketplace skill packs into `app/`. See `harness/state/AGENT_ROUTING.md` for doc precedence and `.cursor/skills/` for repo-local agent workflows only.

### 1.1 Cinema / Movie carve-out (explicit allow-list)
When implementing the **movie / universe** initiative per `harness/state/phases.json` phases **M0–M7**, agents may additionally:
* Add **new** modules: `app/pipelines/movie_pipeline.py`, `app/services/universe/**`, `app/services/cinema/**`, `app/services/production_harness/**` (VCE director, pairing, QC), `app/services/studio_media/**` (shared visual backends), `app/services/studio_catalog/**` (import via `services.studio_catalog.api` only from other packages), `app/services/compute_hub/**` (zero-tunnel Colab Drive mailbox client), `app/control_api/**`, `client/` (control-plane PWA), `config/colab_hub/**`, `notebooks/gpu_hub_worker.ipynb`, `scripts/rclone_hub_sync.sh`.
* Apply **limited** backward-compatible extensions to `composer.create_video`, voice/cache, `checkpoint`, and thin opt-in hooks in `image_generator` / `openrouter_video_generator` / `voice_generator` for studio catalog reuse and Colab Compute Hub failover.
* Extend CLI with `universe`, `movie`, `produce`, `run --pipeline movie`, `catalog`, and `hub` subcommands (invoked via `./run.sh …` → `studio …`); extend `pipelines.yaml` / `playlists.yaml` with movie + catalog keys.
* Mount `universes/` and `compute_hub/` in Docker; persist `output/clawupload_studio.db` and `output/archive/blobs/`.
* **Compute policy (default):** Colab Batch Compute Hub first (zero-tunnel Drive mailbox) → budget OpenRouter API failover (and `gTTS` CPU voice fallback when Colab and OpenRouter TTS are unavailable). Boolean toggles (`compute_hub.route.{llm,image,video,voice,transcribe,lipsync}`) control Hub vs. OpenRouter per task; precedence is **non-empty env var > `StudioState` > default**. `enqueue_if_offline` defaults to `False` (no orphan pending jobs). Supports **Free `T4` (15 GB)**, **Free `TPU v5e-1` (`llm_batch` only; media defers to `T4` or fails over to OpenRouter per `tpu_media_policy`)**, and **Pro/Ultra `L4`/`A100`**. Unified voice selection (`voice.provider`: `colab_hub:<engine>` \| `openrouter:<slug>` \| `gtts`) makes whichever engine you pick the main voice engine across Shorts, Long, and Movie (one engine voices all characters via `speaker_wav` / `voice_preset`); default commercial-safe Colab TTS is **`colab_hub:qwen3_tts` (Apache 2.0)** (`kokoro` / `zonos` also Apache 2.0; `xtts_v2` optional CPML non-commercial, Colab-only — local laptop XTTS is removed). OpenRouter TTS fallback uses `POST /api/v1/audio/speech` (default `inworld/tts-2-flash`). Live OpenRouter pricing (`app/utils/openrouter_pricing.py`) queries `/api/v1/models`, `/api/v1/videos/models`, and `/api/v1/audio/speech/models` (30-min cache; `model_capabilities.yaml` offline fallback) powering `GET /v1/pricing/estimate` across Shorts, Long, and Cinema. Skip local AI model probes (`COLAB_HUB_SKIP_LOCAL_AI=1`); never expose Colab via ngrok/Cloudflare tunnels and never write secrets into `compute_hub/` manifests (asset files stage under `inputs/`).
* **Cinema realism & Plan 3 (`M8`+):** Movies default to `zoom_ratio=0.0` (`director_camera_mode=True` — no forced Ken Burns zoom unless `shot_list.json` requests motion; Shorts/Long `0.02` unchanged). Character canon packs, location plates, and `Qwen3-TTS VoiceDesign` voice seeds are auto-generated from text (`manual uploads optional`). Movie bulk silent video defaults to **`bytedance/seedance-2.5-flash`** (\$0.06726/s 480p · \$0.143/s 720p; `seedance-1-5-pro` retired Nov 2026) with `frame_images` (`first_frame`) + FFmpeg last-frame chaining across matching `location_id`s, `cinema.render_mode: hybrid | all_video`, `I2VRejectedError` pause on HTTP 400 unless `allow_t2v_fallback=true`, hard `cinema.max_movie_cost_usd` cap (\$20 default via `spend_ledger.json`), and talking close-up lip-sync (`Free T4 MuseTalk` \$0 → `alibaba/happywan` @ 480p / `google/gemini-omni-1.2-flash` @ 720p failover within cap). Structured secret-free run tracing writes `output/traces/<pipeline>/<run_id>/events.jsonl` across Shorts, Long, and Movie (`studio runs list|trace`, `GET /v1/runs/{id}/trace`).
* **Catalog reuse:** vertical-local — movie uses `CinemaCanonReuseService` / `cinema_generations` only (`cinema_reuse.mode: cinema_only` in `phases.json`); shorts/long use `PublishReuseService` only. Shared `media_blobs` is archive dedup, not cross-index lookup.
* **Vertical separation & agentic boundary (`M9`/`M10`/`P10`):** Shorts and Long remain **deterministic pipelines** (no lip-sync, no last-frame I2V chaining, no LangGraph loop inside rendering; optional upstream curator agent writes topic queues only). **LangGraph** applies *only* to Cinema's crew graph (`M9`: 5 core AI roles + 8 deterministic tool nodes + human `interrupt()` gates + max-2 repairs). The **Casting Director** plane (`M10`) supports two-way casting: chat is **strictly read-only** (`Propose → Confirm → Lock`), while episode planning honors `auto_cast_policy` (`confirm_all` \| `auto_minor_only` \| `auto_all`), protects `authority: "creator"` / `pinned` mandates, and **soft-retires** unused `ai_auto` characters (`dormant`/`departed`/`deceased`/`flashback_only` — never deletes YAML). **OpenTelemetry** is an opt-in exporter adapter inside `run_trace.py` (`events.jsonl` stays primary). Candidate `thinkingmachines/inkling-2-mini` (OpenRouter API only — text/vision critic, not media gen, not Free T4 self-host) must be live-verified before locking.
**Still forbidden:** rewriting shorts/long pipeline control flow or changing `scene_builder` contracts for existing pipelines. **Allowed (P1+):** extend `topic_store` with audit/CRUD helpers and CLI `topics` commands without changing `next_unprocessed_topic` / `mark_topic_processed` semantics used by Shorts runs.

---

## 2. Command Matrix & System Lifecycle
ClawUpload is controlled via the `run.sh` entry point, which wraps docker execution.

| Command | Action / Context |
| :--- | :--- |
| `./run.sh status` | Runs the cli dashboard to show scheduler, redis, and video statistics. |
| `./run.sh list playlists` | Displays target YouTube playlists. |
| `./run.sh list channels` | Lists available Shorts pipeline channels. |
| `./run.sh list niches` | Lists available Long-form pipeline niches. |
| `./run.sh run --pipeline [shorts/long/movie]` | Executes a pipeline generation pass. Movie requires universe/character/profile/duration flags (see OPERATIONS_MANUAL §15). |
| `./run.sh universe <cmd>` | Universe registry: `list`, `show`, `init`, `character add`, `series add`. |
| `./run.sh catalog <cmd>` | Studio catalog stats: `publish-stats`, `cinema-stats`. |
| `./run.sh topics <cmd>` | Shorts topic audit/CRUD: `list`, `audit`, `add`, `edit`, `delete`, `unmark` (requires `--channel`). |
| `./run.sh channels <cmd>` | Channel discovery: `list`, `activate` (Omni profiles merged with `.env` suffix keys). |
| `./run.sh movie approve` / `resume` / `estimate` | Cinema harness stage approvals, post-approval render, and pre-run cost estimate (`OPERATIONS_MANUAL` §15). |
| `./run.sh runs list` / `trace --run-id <id>` | Inspect secret-free JSONL decision & model I/O traces across Shorts, Long, and Movie. |
| `./run.sh produce --brief …` | One-instruction movie intake (wraps `run --pipeline movie`). |
| `PYTHONPATH=app python -m control_api.main` | Dev Control API + built `client/dist` PWA (Tailscale; see `CONTROL_API_*` env). |
| `./run.sh bash` | Spawns an interactive shell inside the ClawUpload container. |
| `bash harness/verify.sh` | Runs the Three-Layer verification gates. |

---

## 3. Backend Definition of Done (DoD)
All backend changes (new logic, integrations, or helpers) must satisfy:
1. **TDD Mandate**: Write your unit (or integration) tests *before* implementing any new python features.
2. **Layering Architecture Invariants**:
   - Dependencies must always flow downwards: `cli` -> `pipelines` -> `services` -> `core` / `utils`.
   - Direct imports from lower layers back into higher layers (e.g. `services` importing `pipelines`) or circular dependency chains (e.g., `services.audio` -> `services.video` -> `services.audio`) are strictly forbidden.
3. **API Boundaries**: Avoid "mock creep". When writing tests, mock third-party external integrations (such as OpenRouter, YouTube API, XTTS servers) using explicit, strict mock definitions. Do not mock internal business logic layers or state machines.

---

## 4. Frontend & Visual Definition of Done (DoD)
When developing or editing interactive visual assets (`client/` PWA and dashboards):
1. **ClawUpload Brand System & CSS Tokens**:
   - Ground the `client/` studio PWA in the arcade-claw stamp identity (`assets/.html`): warm espresso charcoal (`#1B1917`, canvas `#141210`, surface `#23201D`, elevated `#2C2824`), parchment cream ink (`#EDE3CF`, stone `#B5A996`), and vermilion signal red (`#D9432B` graphics, `#C83A23` AA text-safe button fill with `#FFF7EA` label, `#EB725C` AA text links).
   - Define all colors, radii, spacing, and transitions as CSS variable tokens in `client/src/styles/tokens.css` (zero raw hex/rgb/rgba outside `:root` definitions). Use flat matte tonal elevation instead of frosted-glass blur soup; reserve subtle grain strictly for hero surfaces.
2. **Layout & Grid Density**: Utilize a strict 4px spacing scale (`--space-1..7`). Keep densities aligned using padding/margin tokens and `tabular-nums` for spend, duration, and queue metrics.
3. **Motion Design & Physics**:
   - Limit motion to user-triggered state changes (`transform` / `opacity` only; never `transition: all`).
   - Use custom cubic-bezier spring/out curves and honor `prefers-reduced-motion`.
4. **State Machine Transitions**:
   - Interactive components must implement the standard 8-state machine (Idle, Hover, Focus-visible, Pressed, Loading, Success, Failure, Disabled) with corresponding visual transitions.
5. **A11y & Offline Safety**: Ensure keyboard navigability, visible `:focus-visible` rings, semantic HTML (`<button>`, `<a>`, `<label>`), `aria-label` on icon buttons, `color-scheme: dark`, and zero mandatory external CDN/font fetches.

---

## 5. Pre-Commit Verification Gate
Before completing any coding task:
1. Execute `bash harness/verify.sh`.
2. Inspect the fitness sensor scores reported. Any architectural layering or CSS design token compliance failure will halt the gate. Resolve the failures before wrapping up your turn.
