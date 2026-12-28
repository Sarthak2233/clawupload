---
name: VCE Governance Recalibration
overview: Recalibrate cinema phases (M3–M7), centralize harness governance, and implement a toggleable Visual Continuity Engine with script/checkpoint approvals, OpenRouter–lite vs ComfyUI–full pairing (XTTS-style), and CLI + Control API capability warnings when configuration cannot deliver the chosen mode.
todos:
  - id: gov-phases-18
    content: "phases.json v1.8: M7 VCE, M5/M6 acceptance split, product_invariants.visual_continuity"
    status: completed
  - id: gov-docs-pairing
    content: CAPABILITY_PAIRING.md + update PRODUCT_LENS, PRODUCTION_HARNESS, PLAN_INDEX, STUDIO_CAPABILITY_MATRIX, skill_registry
    status: completed
  - id: sensor-pairing-fitness
    content: harness/sensors/pairing_fitness.py + verify.sh
    status: completed
  - id: m6-approvals-director
    content: approvals.json, ProductionDirector, movie approve/resume CLI, checkpoint stages (TDD)
    status: completed
  - id: m7-capability-resolver
    content: ContinuityProfile, model_capabilities.yaml, CapabilityResolver, VisualContinuityPlan (TDD)
    status: completed
  - id: api-capabilities
    content: GET /v1/studio/capabilities + CLI status pairing rows
    status: completed
  - id: m7-lite-refs
    content: Pass character reference_images to VisualBackend; optional screenplay.md export; CanonRefs stage skip rules
    status: completed
  - id: m7-comfyui-client
    content: Minimal ComfyUIVisualBackend HTTP implementation + config workflow IDs
    status: completed
  - id: ops-skills-update
    content: OPERATIONS_MANUAL continuity env table; cinema-continuity/showrunner skills for approvals+pairing
    status: completed
isProject: false
---

# Visual Continuity, pairing, and harness governance

## Your intent (consolidated)

- **One studio harness** for cinema: script approved first, then optional canon refs, board, keyframes/clips, continuity, cut.
- **OpenRouter-only** as default cloud path; **local ComfyUI** when configured for real conditioning (IP-Adapter / workflows)—mirroring **XTTS check + gTTS fallback** in [`voice_fallback_resolver.py`](app/services/universe/voice_fallback_resolver.py).
- **Toggleable profiles** (`off` / `lite` / `full`) without forking pipelines; fail-fast or warn when mode and infra **do not pair**.
- **Governance**: `phases.json` truth, docs, sensors, skills registry, and API/CLI **capability surface** for operators and future phone UI (your choice: **CLI + Control API JSON**, not HTML in v1).

**Risk tier:** `high` for staged director + ComfyUI client; `moderate` for approvals + pairing report + phase/doc recalibration. Publish shorts/long **unchanged** (AGENTS zero-touch).

---

## Recommendation

Introduce **`ContinuityProfile` + `CapabilityResolver`** as the single configuration brain, refactor movie execution into **`ProductionDirector`** (stage machine + `approvals.json`), add **phase M7 (Visual Continuity Engine)**, and **split/extend M6** for gates/resume. Expose pairing via **`GET /v1/studio/capabilities`** and enrich **`cli status`**—same payload shape.

### Why this fits ClawUpload

| Existing piece | Extends to |
|----------------|------------|
| [`ModelRouter`](app/services/production_harness/model_router.py) | Profile-aware backend + pairing validation |
| [`production_manifest`](app/services/production_harness/manifest.py) + QC | Approval states + blocked stage reasons |
| [`VoicePlan`](app/services/universe/voice_fallback_resolver.py) | **`VisualContinuityPlan`** (mode, effective_backend, warnings) |
| Universe `reference_images` + cinema catalog | Canon ref packs + `refs` in [`movie_assembler`](app/services/cinema/movie_assembler.py) (today `refs=[]`) |
| M3 `acceptance_remaining` resume | Stage-scoped `--resume` + `movie approve` |
| [`pipelines.yaml`](app/configs/pipelines.yaml) movie profiles | `continuity` block + OpenRouter model capability metadata |

### Failure / trade-offs

- **Lite** will not equal **full** identity lock; warnings must say so explicitly when `continuity.mode=full` but ComfyUI down (downgrade only if `continuity.allow_downgrade=true`, else block).
- Long episodes remain **cost/latency** heavy; reuse + approval before I2V limits waste.
- ComfyUI workflows are **ops-owned** (versioned workflow IDs in config)—code supplies HTTP client + parameters, not every graph in-repo.

---

## Governance model (single precedence chain)

```mermaid
flowchart TB
  phases[harness/state/phases.json]
  lens[docs/PRODUCT_LENS.md]
  harness_doc[harness/state/PRODUCTION_HARNESS.md]
  pairing_doc[harness/state/CAPABILITY_PAIRING.md NEW]
  skill_reg[harness/state/skill_registry.md]
  agents[AGENTS.md]
  code[app/services/production_harness]

  phases --> lens
  lens --> harness_doc
  harness_doc --> pairing_doc
  pairing_doc --> skill_reg
  agents --> code
  phases --> code
```

| Artifact | Role |
|----------|------|
| [`phases.json`](harness/state/phases.json) | **v1.8** recalibration: M6 = gates/resume/API; **M7** = VCE + pairing; M5 scope narrows to diagram/polish or defers ComfyUI impl to M7 |
| [`PLAN_INDEX.md`](harness/state/PLAN_INDEX.md) | Link CAPABILITY_PAIRING, agent routing for continuity work |
| [`PRODUCT_LENS.md`](docs/PRODUCT_LENS.md) | Add continuity modes + approval philosophy |
| [`STUDIO_CAPABILITY_MATRIX.md`](docs/STUDIO_CAPABILITY_MATRIX.md) | Rows for approvals, CanonRefs, pairing |
| **NEW** [`harness/state/CAPABILITY_PAIRING.md`](harness/state/CAPABILITY_PAIRING.md) | Matrix: profile × backend × OpenRouter model features; downgrade rules |
| [`PRODUCTION_HARNESS.md`](harness/state/PRODUCTION_HARNESS.md) | Update stage graph + approval file schema |
| **Harness sensor** `pairing_fitness.py` | Assert `product_invariants.visual_continuity` keys + capabilities route registered |

**`product_invariants` (new block in phases.json):**

```json
"visual_continuity": {
  "modes": ["off", "lite", "full"],
  "default_mode": "lite",
  "lite_backend": "openrouter",
  "full_backend": "comfyui",
  "require_script_approval_default": true,
  "pairing_policy": "warn_and_block_render"
}
```

---

## Phase recalibration (cinema track)

Do **not** mark M3/M6 done prematurely; **add M7** and clarify ownership.

| Phase | Status after plan | Goal |
|-------|-------------------|------|
| **M3** | partial | LLM beats (done), OpenRouter cinema ingest, upload, **stage resume** (moved detail to M6) |
| **M3.5** | partial → **done** when optional default duration lands | Episode standards (mostly met) |
| **M6** | partial → expand | **Staged director**, `approvals.json`, `movie approve`, `--resume`, extend checkpoint; wire director in [`movie_pipeline`](app/pipelines/movie_pipeline.py) |
| **M7** | **new** pending | **Visual Continuity Engine**: `ContinuityProfile`, asset director hooks, ref checkpoint, pass refs, ComfyUI HTTP client (minimal workflow invoke), `CapabilityResolver`, CLI+API warnings |
| **M5** | partial | Keep SRT/J-L/svg; **ComfyUI “working backend”** acceptance moves to **M7** `acceptance_met` to avoid duplicate truth |

**P-track touch:** M4 adds `GET /v1/studio/capabilities` (and later approve/resume on P4)—does not block P1.

**`acceptance_remaining` examples to add:**

- M6: Story approval blocks render; resume continues next stage; API returns `blocked_reason`
- M7: `full` without ComfyUI → 422/warning in capabilities; lite passes refs from character YAML; pairing report in status

---

## Runtime architecture

### 1. Configuration load order

`ContinuityProfile.from_sources(cli, studio_state, env, pipelines.yaml)` — same precedence as music/voice.

Suggested keys (env + optional `cinema.continuity.*` in StudioState):

- `CLAWUPLOAD_CONTINUITY_MODE` — `off` | `lite` | `full`
- `CLAWUPLOAD_CINEMA_VISUAL_BACKEND` — existing router
- `COMFYUI_BASE_URL` — like `XTTS_SERVICE_URL`
- `CLAWUPLOAD_REQUIRE_SCRIPT_APPROVAL` — default true for production
- `CLAWUPLOAD_REQUIRE_KEYFRAME_APPROVAL` — default true when `full`
- `CLAWUPLOAD_CONTINUITY_ALLOW_DOWNGRADE` — default false
- OpenRouter models: reuse `OPENROUTER_*` + **new** [`app/configs/model_capabilities.yaml`](app/configs/model_capabilities.yaml) (image_ref, i2v, max_duration) for pairing logic

### 2. Capability resolver (pairing)

**NEW** [`app/services/production_harness/capability_resolver.py`](app/services/production_harness/capability_resolver.py):

```mermaid
flowchart LR
  profile[ContinuityProfile]
  openrouter[OpenRouter key and model caps]
  comfy[ComfyUI health probe]
  refs[Canon ref pack status]
  plan[VisualContinuityPlan]

  profile --> resolver[CapabilityResolver.resolve]
  openrouter --> resolver
  comfy --> resolver
  refs --> resolver
  resolver --> plan
```

**`VisualContinuityPlan`** fields (mirror `VoicePlan`):

- `requested_mode`, `effective_mode`, `effective_backend`
- `pairings[]` — `{ component, requested, actual, status: ok|degraded|unavailable }`
- `warnings[]` — human strings for UI
- `can_start_render: bool`, `blocked_reason: str | null`

Rules (document in CAPABILITY_PAIRING.md):

| Requested | ComfyUI | OpenRouter image+I2V | Result |
|-----------|---------|----------------------|--------|
| `full` | up + workflow OK | any | effective `full` / comfyui |
| `full` | down | — | **block** (or downgrade to `lite` only if allow_downgrade) + warning |
| `lite` | any | models support refs/I2V | effective `lite` / openrouter |
| `lite` | any | weak models | `lite` + **warnings** (prompt-only + catalog reuse) |
| `off` | any | any | placeholder/openrouter stills, no ref gate |

**Health checks:**

- ComfyUI: `GET {COMFYUI_BASE_URL}/system_stats` or lightweight queue endpoint (TBD in impl; timeout 2s like XTTS).
- OpenRouter: key present + selected models exist in `model_capabilities.yaml`.

### 3. Staged director + approvals

**NEW** [`app/services/production_harness/director.py`](app/services/production_harness/director.py) — orchestrates stages; **`MoviePipeline.run()`** becomes thin wrapper.

Stages:

```mermaid
stateDiagram-v2
  direction TB
  Intake --> Story
  Story --> StoryApprove
  StoryApprove --> CanonRefs: full_or_lite_with_refs
  StoryApprove --> Board: off_or_skip_refs
  CanonRefs --> CanonRefsApprove
  CanonRefsApprove --> Board
  Board --> BoardApprove: if configured
  BoardApprove --> Picture
  Board --> Picture: skip_board_approve
  Picture --> PictureApprove: keyframe_gate
  PictureApprove --> Sound
  Picture --> Sound: no_keyframe_gate
  Sound --> Cut
```

**Artifacts per run** (`output/movies/<universe>/<run_id>/`):

- Existing: `beat_sheet.json`, `shot_list.json`, `qc_report.json`, `production_manifest.json`
- **NEW** `approvals.json` — per-stage `pending|approved|rejected|skipped` + timestamp/note
- **NEW** optional `screenplay.md` — generated from beat sheet for human review (export only; JSON remains source of truth)

**CLI (M6):**

- `movie approve --run-id ID --stage Story|CanonRefs|Board|Picture [--note …]`
- `run --pipeline movie --resume --run-id ID` (loads checkpoint + approvals)
- Movie run preamble prints top 3 `warnings` from `VisualContinuityPlan`

**Default:** stop after Story with `approvals.Story=pending` unless `CLAWUPLOAD_REQUIRE_SCRIPT_APPROVAL=0` or `--auto-approve` (dev only, documented).

### 4. Visual Continuity Engine layers (M7, profile-gated)

| Layer | Module (proposed) | `lite` | `full` |
|-------|-------------------|--------|--------|
| Visual Asset Director | `services/cinema/asset_director.py` | LLM tags entities on beat sheet | + persist env/prop/style bible snippets under `universes/` |
| Reference generator | `services/cinema/ref_generator.py` | OpenRouter stills → `universes/.../refs/` + catalog blob | Comfy workflow batch |
| Conditioning | backends | OpenRouter multimodal when cap allows; else prompt + reuse | ComfyUI client in [`visual_backend.py`](app/services/cinema/visual_backend.py) |
| Shot production | assembler + director | still → optional I2V | approve keyframe → Comfy I2V |
| Continuity supervisor | extend [`continuity_supervisor.py`](app/services/cinema/continuity_supervisor.py) | rules + approval gates | + optional vision QC (`CLAWUPLOAD_CONTINUITY_VISION`) |

**Lite quick win in M7 slice 1:** Pass `CharacterSheet.reference_images` into `generate_still(..., refs=...)` in assembler.

### 5. Operator surfaces (CLI + API)

**CLI [`status`](app/cli/main.py):** New rows — Continuity mode, ComfyUI health, OpenRouter pairing, effective backend, warning count (reuse table pattern from XTTS).

**API** [`app/control_api/main.py`](app/control_api/main.py):

- `GET /v1/studio/capabilities` → JSON schema:

```json
{
  "voice": { "xtts_url", "xtts_online", "effective_provider" },
  "visual_continuity": {
    "requested_mode", "effective_mode", "effective_backend",
    "comfyui_online", "openrouter_configured",
    "pairings": [], "warnings": [], "can_start_movie_render"
  },
  "openrouter_models": { "image", "video", "capabilities" }
}
```

Phone UI (P4) consumes this later; no HTML work in this plan.

**Control API movie runs:** Return `run_id`, `status: blocked_at_story_approval | planning_complete | rendered`, `capabilities_snapshot` hash optional.

---

## Implementation sequence (TDD, AGENTS carve-out)

### Wave A — Governance (docs + phases only)

- Bump `phases.json` to **1.8**: M7 definition, M5/M6 acceptance split, `product_invariants.visual_continuity`
- Add `CAPABILITY_PAIRING.md`; update PRODUCT_LENS, PRODUCTION_HARNESS, PLAN_INDEX, OPERATIONS_MANUAL §15
- Sensor `pairing_fitness.py` + `verify.sh`
- `.cursor/skills/cinema-continuity` + `cinema-showrunner` — approval + pairing operator notes

### Wave B — Approvals + director (M6)

- Tests first: `approvals.json` schema, director blocks render, approve unlocks next stage
- `director.py`, `approvals.py`, extend `PipelineCheckpoint` (`current_stage`, `approvals_path`)
- CLI `movie approve`, `--resume`, `--run-id`
- Refactor [`movie_pipeline.py`](app/pipelines/movie_pipeline.py) to call director (minimal diff to stages)

### Wave C — Capability resolver (M7a)

- `model_capabilities.yaml` + `CapabilityResolver` + `VisualContinuityPlan`
- `GET /v1/studio/capabilities` + CLI status integration
- Unit tests: pairing matrix cases (full+no ComfyUI blocks, lite+weak model warns)

### Wave D — Lite continuity (M7b)

- Wire refs in assembler; optional `screenplay.md` export
- CanonRefs stage (skipped when `off`; lite uses existing YAML refs)
- Document OpenRouter model selection for I2V in OPERATIONS_MANUAL

### Wave E — ComfyUI client (M7c, optional follow-up)

- Implement `ComfyUIVisualBackend` HTTP queue (workflow template ID from config)
- M5 diagram/polish in parallel

---

## Skills and agent routing (harness usage)

| Task | Skill |
|------|--------|
| Phase/doc truth | phases.json + PLAN_INDEX |
| Continuity/pairing impl | cinema-continuity, cinema-episode-craft, cinema-showrunner |
| Catalog/refs | studio-catalog-tdd, movie-universe-tdd |
| API | verify-pipeline after each wave |
| Trade-offs | right-interaction |

Update [`skill_registry.md`](harness/state/skill_registry.md): ComfyUI = **full continuity**; OpenRouter caps file = **lite pairing**.

---

## Open decisions (defaults chosen if silent)

| Decision | Plan default |
|----------|----------------|
| Script review artifact | Beat JSON + optional `screenplay.md` export |
| Approve UX v1 | CLI `movie approve` + API stub `POST /v1/movie/runs/{id}/approve` (M6 optional) |
| Auto-run after approve | **Manual** `--resume` only (simpler, VPS-safe) |
| Downgrade full→lite | **Block** unless `allow_downgrade=true` |

---

## Out of scope (this plan)

- Rewriting shorts/long pipelines or publish reuse policy
- Full vision-model continuity blocking (advisory first in M7)
- Phone UI implementation (P4); only capabilities JSON
- Editing the archived Cursor plan file for AI-native evolution