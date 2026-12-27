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
6. **Produce** — `ModelRouter` → `VisualBackend` (still/clip per shot).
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
| Sound | future dialogue/TTS | VO script in manifest |
| Editor | shared `composer` | `final.mp4` |

## Model router

Env: `CLAWUPLOAD_CINEMA_VISUAL_BACKEND` = `placeholder` | `openrouter` | `runway` | `veo`.

| Backend | Keys | Notes |
|---------|------|--------|
| `placeholder` | none | PIL placeholder stills (MVP default) |
| `openrouter` | `OPENROUTER_API_KEY` | Still + clip via existing generators |
| `runway` | `RUNWAY_API_SECRET` | Adapter stub until configured |
| `veo` | `GOOGLE_API_KEY` / Vertex | Adapter stub until configured |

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

Do not mark M3/M6 `done` until `acceptance_remaining` in `phases.json` is empty.