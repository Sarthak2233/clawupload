# Production harness (design)

Inner intelligence layer: **one user brief** → multi-stage production → QC → human checkpoints.

Implementation: [`app/services/production_harness/`](../../app/services/production_harness/).

## Approvals (`approvals.json`)

Stages: **Story** (beat sheet), **CanonRefs** (ref packs; skipped in `lite` when YAML refs exist), **Board**, **Picture** (when `CLAWUPLOAD_REQUIRE_KEYFRAME_APPROVAL` or `full` mode).

CLI: `movie approve --universe U --run-id ID --stage Story`. Resume render: `movie resume` (manual after approve; no auto-run).

## Stages (director state machine)

1. **Intake** — `CreativeBrief` (NL text or file) → `ProductionSpec` (`brief_compiler.py`).
2. **Budget** — `duration_budgeter.compute_budget` (existing cinema service).
3. **Screenplay** — LLM beat sheet (`llm_orchestrator.build_beat_sheet`).
4. **Storyboard** — `shot_planner.build_shot_list` (+ cinematography enrichment).
5. **Continuity gate** — `audit_continuity` (rule-based).
6. **Produce** — `resolve_visual_backend` (`services/studio_media`) → still/clip per shot.
7. **Shot QC** — computational sensors + lightweight `shot_reviewer` hints.
8. **Repair** — bounded retries (`repair.py`, max attempts per shot).
9. **Assemble** — `movie_assembler.compose_movie_mp4`.
10. **Master QC** — duration vs budget (`runtime_qc.run_master_qc`).
11. **Checkpoint** — `production_manifest.json` + optional `screenplay.md` for human review.
12. **Director** — [`director.py`](../../app/services/production_harness/director.py) `ProductionDirector` orchestrates planning, approvals, and render.

## Agent roles (prompt packs, not separate products)

| Role | Module / prompt key | Output |
|------|---------------------|--------|
| Creative director | `brief_compiler` | `ProductionSpec` |
| Screenwriter | `cinema_beat_sheet` | Beat JSON with acts |
| Storyboarder | shot list builder | `shot_list.json` |
| Cinematographer | `cinema_cinematography` | shot_type, camera_movement |
| Continuity | `continuity_supervisor` | `continuity_report.json` |
| Sound | `dialogue_audio.py` + `voice_seed.py` (`M8`) | Per-character dialogue WAV timeline or narrator fallback |
| Editor | shared `composer` (`director_camera_mode`) | `final.mp4` (`zoom_ratio=0.0` default; motion only if shot demands) |
| **Casting Director** *(planned `M10`)* | Conversational `casting_director.py` | Read-only chat + structured `CastingProposal` → **explicit lock** injects YAML + `casting_ledger.yaml` |

## Visual backends (`services/studio_media`)

Env: `CLAWUPLOAD_CINEMA_VISUAL_BACKEND` = `placeholder` | `colab_hub` | `openrouter` | `comfyui`.

| Backend | Keys / Path | Notes |
|---------|-------------|-------|
| `colab_hub` | `COLAB_HUB_DIR` (`compute_hub`) + optional `OPENROUTER_API_KEY` | Zero-tunnel Drive mailbox first; fails over to `openrouter` (then `placeholder`) on offline/failed/timeout |
| `placeholder` | none | PIL placeholder stills (safety net) |
| `openrouter` | `OPENROUTER_API_KEY` | Still + clip via `image_generator` / `openrouter_video_generator` |
| `comfyui` | `COMFYUI_BASE_URL`, `COMFYUI_WORKFLOW_STILL_JSON` | Optional direct ComfyUI for `full` continuity |

`ModelRouter` in `production_harness` is a thin shim over `resolve_visual_backend`.

## Checkpoints (human labels)

Written to `production_manifest.json` beside `manifest.json`:

- **Story** — beat_sheet path + summary
- **Board** — shot_list path
- **Picture** — per-shot production status (from QC)
- **Sound** — narrator script excerpt
- **Cut** — final video path when rendered

## NL revisions

`parse_revision_prompt(text)` → `{ stage, shot_index?, action }` for CLI/API follow-up (P4 UI later).

## Control plane client mapping (`client/`)

| Harness / API | PWA screen |
|---------------|------------|
| Settings + `GET /v1/health` | Connection |
| `GET /v1/status` | Status |
| `GET /v1/topics` | Topic audit |
| `POST/GET /v1/runs` | Produce + run progress |
| `POST …/approve` + `approvals.json` | Cinema approvals |
| `GET /v1/studio/capabilities` | Infra (pairing warnings) |

Examples:

- “Make scene 12 moodier” → `action=regen_shot`, `shot_index=12`
- “Shorten cold open” → `action=rebudget`, `stage=Story`

## Repair policy

- Default **2** attempts per failed shot (`CLAWUPLOAD_CINEMA_REPAIR_MAX`).
- No infinite loops; failures surface in `qc_report.json` and block render when severity `error`.

## Phases

| Phase | Scope |
|-------|--------|
| M3 | LLM beats, OpenRouter visuals, upload/resume (remaining) |
| M3.5 | `episode_standards`, watchability acceptance strings |
| M6 | This harness (brief, manifest, QC, repair, router) — **partial** in repo |
| M8 | Character Voice-Over (`Qwen3-TTS VoiceDesign` Apache 2.0), auto-generated Character/Location canon packs, director-explicit camera motion — **partial** in repo |
| M9 | Agentic Cinema Crew — `M9a` LangGraph core (5 core AI roles + 8 Python tool nodes + Gate A `interrupt()` + opt-in OTel exporter) & `M9b` Inkling 2 Mini live eval + Vision Critic + max-2 `ShotRepairNode` + Gate B — **pending** |
| M10 | Conversational Casting Director Plane — persistent Writers' Room chat, character lifecycle (`active`/`departed`/`deceased`/`flashback_only`), `casting_ledger.yaml`, strict `Propose → Confirm → Lock` injection — **pending** |
| P10 | Educational Long-form topic queue (`topics/long_<NICHE>.txt`) + optional upstream topic-curator agent (no lip-sync / no I2V chaining) — **pending** |

## Vertical Scope & Agentic Boundaries (`M9` / `M10` / `P10`)

- **Shorts & Long stay deterministic:** Do **not** wrap Shorts or Long rendering inside LangGraph loops, and do **not** add lip-sync or last-frame I2V chaining to them. Educational Long videos rely on cohesive art style, strong structure, and a warm single narrator (`P10` adds an optional topic queue + upstream curator agent that only proposes ideas for review).
- **LangGraph belongs strictly inside Cinema (`M9`):** 5 core AI crew roles (`Showrunner`, `Screenwriter`, `Director/DP`, `Script Supervisor + Vision Critic`, `Master QA`) + 8 deterministic Python tool nodes + human `interrupt()` approval gates + max-2 bounded retries.
- **Two-way Casting Director rules (`M10`):** Chat turns stay **strictly read-only** (`Propose → Confirm → Lock`). During episode planning, `reconcile_script_cast()` supports both **Creator-Driven** mandates (`authority: "creator"`, `pinned: true` — script writes around them, AI cannot kill/overwrite) and **Crew-Driven** evolution per `auto_cast_policy` (`confirm_all` default \| `auto_minor_only` \| `auto_all`). Removals are **soft-retirements only** (`active | dormant | departed | deceased | flashback_only` — never delete character YAML), and YAML injection (\$0) stays separate from paid canon/voice WAV generation.
- **OpenTelemetry (`M9a`) is an opt-in exporter, not a replacement:** `output/traces/<pipeline>/<run_id>/events.jsonl` stays the offline-safe primary trace store; an optional OTel sink adapter inside `run_trace.py` mirrors events to `gen_ai.*` spans without touching all 15 instrumented services.
- **Candidate writer / vision critic (`M9b`):** `thinkingmachines/inkling-2-mini` (via OpenRouter API — **not** self-hosted on Free Colab `T4`, and **not** an image/video generator). Verify live OpenRouter slug and pricing before locking it in `model_capabilities.yaml`.

Do not mark M3/M6 `done` until `acceptance_remaining` in `phases.json` is empty.