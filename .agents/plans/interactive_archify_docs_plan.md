# Implementation Plan (v4): Complete Interactive Archify Docs + Auto-Doc-Sync Rule + `.cursor/` → `.agents/` Consolidation (30 Diagrams + 30 Stories + 9 Explainers)

## Goal Description

Your comment caught a major gap in v1: the original 21 diagrams covered high-level pipelines and architecture, but **skipped dedicated diagrams for the internal modules, services, and every storage engine** in ClawUpload.

This updated v2 plan expands the **standalone offline (`file://`) interactive documentation** — still with **zero backend or PWA changes** — to cover **100% of the repository's 16 `app/services/*` packages, core/utils/config layers, databases, caches, and file stores**:

1. **30 Interactive Drilldown Diagrams (up from 21 → +9 new deep-dive diagrams):**
   - Adds **9 new module/service/storage diagrams** documenting every single storage engine, database, cache, and Python module across `app/services/`, `app/core/`, `app/utils/`, `app/configs/`, `client/src/`, `config/`, `docker/`, and `notebooks/`.
   - Every supported diagram (`architecture`, `workflow`, `sequence`, `dataflow`, `lifecycle` — **27 of 30**) gets **dual-layer `explanation` prose** (plain English first, exact technical modules/routes/tables/invariants right after) and **verified pinned repository `sources`** (`path` + exact line range against `HEAD`).
   - All 30 diagrams get cross-diagram navigation (`href`/`drilldowns` on parent nodes + `meta.parentHref` Back links on children).
2. **30 Guided Story Walkthroughs:** Every single diagram gets an authored `version: 2` Story brief attached via `archify story attach` for live in-browser playback, camera framing, captions, edge traces, pinned code lines, and on-demand WebM/MP4 export — **no bulky MP4/WebM/PPTX binaries committed to git**.
3. **9 Domain Explainer Pages (up from 6 → 9, each ≤ 4 native diagrams):** Scrollable single-file interactive pages combining a direct conclusion, `@steps` illuminating sticky diagrams, `@code` pinned excerpts, comparison tables, and verification checklists.
4. **Slim Branded Offline Hub (`docs/architecture_viewer.html`):** Replaces the 3.2 MB base64-`<img>` viewer with a fast, `token_fitness.py`-compliant ClawUpload portal loading all 9 Explainers and 30 Story-attached interactive diagrams live from `../assets/archify/` via `file://`.
5. **Single Universal `.agents/` Folder + Auto-Doc-Sync Governance:** Moves **everything** out of `.cursor/` (18 rules, 10 skills, 14 historical plans, `hooks.json`) into `.agents/`, deletes `.cursor/`, updates all repo references (`AGENTS.md`, `harness/*`, `docs/PRODUCT_LENS.md`), and upgrades `.agents/rules/07-clawupload-documentation.mdc` into the authoritative Auto-Doc-Sync rule (with a minimal pointer + DoD bullet in `AGENTS.md`) so every future agent automatically keeps the interactive docs in sync.

---

## Existing Rules & Skills Used During Execution

We follow the repo's existing governance rather than inventing parallel standards:
- **`.agents/skills/perfect-docs/SKILL.md`** — one home per fact, Quick Start / Learn / Guides / Reference hierarchy, verified code examples, rigorous cross-links, and link-check discipline across the 9 Explainers, `README.md`, and `SYSTEM_REFERENCE.md`.
- **`.agents/skills/writing-for-agents/SKILL.md`** — positive phrasing, context pointers, minimal context load on `AGENTS.md`, single source of truth, and crisp completion criteria when updating `.agents/rules/07-clawupload-documentation.mdc` and `AGENTS.md`.
- **`.agents/rules/07-clawupload-documentation.mdc`** (moved from `.cursor/rules/`) — canonical doc placement & new auto-sync rule (upgraded in Component 7).
- **`.agents/rules/02-architecture-layering.mdc`, `cinema-architecture.mdc`, `continuity-and-canon.mdc`, `studio-catalog.mdc`, `voice-fallback-matrix.mdc`** — authoritative invariants referenced directly inside node `explanation` prose and Explainer callouts.
- **`.agents/rules/10-visual-design-language.mdc`, `11-layout-and-density.mdc`, `12-motion-and-physics.mdc`, `13-state-transitions.mdc`, `14-data-visualization.mdc`, `16-accessibility-a11y.mdc`** — applied directly to the rebuilt `docs/architecture_viewer.html` hub.

---

## User Review Required

> [!IMPORTANT]
> **All generated Archify HTML bundles live in `assets/archify/`, not `docs/`.**
> `harness/sensors/token_fitness.py` scans `docs/**/*.html` for raw hex/rgb/rgba colors outside `--token:` definitions. Keeping generated Archify outputs flat in `assets/archify/` avoids touching `harness/`, keeps `docs/architecture_viewer.html` 100% token-compliant, and satisfies Archify's same-directory `file://` drilldown requirement.

> [!WARNING]
> **Schema capability difference on `erd` and `tree` diagrams.**
> Only `architecture`, `workflow`, `sequence`, `dataflow`, and `lifecycle` (27 of 30 diagrams) support node `explanation`, `href`, and `drilldowns`. The 1 `erd` (`storage_and_database_schema`) and 2 `tree` diagrams (`assets_and_media_routing`, `codebase_module_dependency_tree`) support `meta.parentHref` and Story walkthroughs (`story attach`), plus full step-by-step explanations and `@steps` inside their Domain Explainers.

> [!NOTE]
> **Pinned code excerpts bind to committed `HEAD` (`a9f460ec9e84c4d3c485b84dad8012c1f3de9a83`).**
> Uncommitted edits stay untouched and are never cited as `@code` sources. `topics/shorts_TOPICSDIGEST.txt` stays untouched and excluded.

---

## Architecture Overview

```mermaid
flowchart LR
  Portal["docs/architecture_viewer.html<br/>(Branded Offline Hub, token-compliant)"]
  subgraph ArchifyDir["assets/archify/ (flat same-directory links)"]
    Explainers["9 Domain Explainers<br/>explainer_*.html (<=4 diagrams each)"]
    Diagrams["30 Interactive Diagrams<br/>*.html (explanations + sources + drilldowns + Story)"]
    SVGBackup["assets/svg_files/*.svg<br/>(Static fallback, 30 SVGs)"]
  end
  Portal -->|"iframe / full-screen link"| Explainers
  Portal -->|"iframe / full-screen link"| Diagrams
  Portal -.->|"fallback link"| SVGBackup
  Diagrams <-->|"href / drilldowns / parentHref"| Diagrams
  Explainers -->|"Open in full Viewer"| Diagrams
```

---

## The 9 NEW Subsystem, Storage, Module & Service Diagrams (+9 → 30 Total)

Every file below was verified directly from disk (`app/services/`, `app/core/`, `app/utils/`, `app/configs/`):

| # | New Diagram Slug & Type | What It Completely Explains |
|---|---|---|
| 22 | **`storage_engines_and_persistence`** (`architecture`) | **ALL storage engines side-by-side** (not just the SQLite catalog!): `output/clawupload_studio.db` (14 tables), `output/cinema_graph.db` (LangGraph `SqliteSaver` + `graph_inspector` 4-tier fallback `sqlite_ro → locked_fallback → trace_fallback → disk_fallback`), `output/studio_state.json` (`core/state.py`), `output/traces/<pipeline>/<run_id>/events.jsonl` (`run_trace.py`), `output/channels/<CH>/*` (`client_secrets.json`, `youtube_token.json`, `openrouter.key`, `runpod_r2.json` `0600`, `env.json`, `playlists.yaml`), `output/channels/<CH>/voice_cache` (fallback `output/voice_cache`), `temp/channels/<CH>/run_state.json` (`PipelineCheckpoint` fallback `temp/run_state.json`), `temp/scripts/{pipeline}_script.txt` (`script_store.py`), `output/topics_processed_<channel>.csv` + `topics/*.txt` (`topic_store.py`), `run_registry` (JSON), `output/movies/<U>/<run_id>/*` (11 JSON/MD artifacts + `edit_notes_v*.json` + `scene_XXX_patched.mp4`), Cloudflare R2 transit bucket, and `LocalMailbox` (`compute_hub/`). Shows **who reads/writes each store, scoping rules, locks, and fallback behavior**. |
| 23 | **`studio_catalog_modules`** (`architecture`) | Complete internals of `app/services/studio_catalog/`: public facade `api.py`, `ports.py`, `catalog.py`, `domain/models.py`, `application/blobs.py`, `application/cinema/*` (`canon_reuse`, `cinema_shot_hash`, `flashback`, `reuse_match`, `session`), `application/publish/*` (`canonical`, `context`, `reuse`, `session`, `similarity`), `backends/from_dsn.py`, `backends/memory/fake_catalog.py` (`memory://`), `backends/sqlite/` (`connection`, `migrate`, `catalog`, and all **9** repos). |
| 24 | **`cinema_services_internals`** (`architecture`) | All **22 modules** in `app/services/cinema/`: story/planning (`llm_orchestrator`, `beat_sheet_schema`, `shot_planner`, `duration_budgeter`, `prompt_compiler`, `casting_director`, `sequel_memory`), state/continuity (`scene_state`, `continuity_supervisor`, `frame_chaining`), audio/visual (`dialogue_audio`, `lipsync_router`, `visual_backend`, `openrouter_visual_backend`), assembly/re-edit (`movie_assembler`, `assembly_mode`, `director_critic`, `edit_notes`, `ffmpeg_patcher`), cost/export (`cost_estimator`, `provider_cost_gate`, `youtube_metadata`). |
| 25 | **`production_harness_and_qc_modules`** (`architecture`) | All **17 modules** in `app/services/production_harness/` incl. `qc/`: orchestration (`director`, `screenplay`, `brief_compiler`, `continuity_profile`, `capability_resolver`, `model_router`, `manifest`, `approvals`), LangGraph graphs (`crew_graph`, `review_loop`), compute/infra (`comfyui_client`, `infra_health`), and the **4 QC modules** (`qc/runtime_qc`, `qc/shot_reviewer`, `qc/vision_critic`, `qc/repair`). |
| 26 | **`universe_and_canon_subsystem`** (`architecture`) | All **8 modules** in `app/services/universe/` (`schema`, `registry`, `series`, `memory`, `portrait`, `location_plate`, `voice_seed`, `voice_fallback_resolver`) + channel-scoped canon files (`episode_log.yaml`, cast portraits, location plates, voice seeds). |
| 27 | **`content_media_video_audio_services`** (`architecture`) | All **24 modules** across the 4 deterministic production service packages: `services/content/` (7: `topic_store`, `topic_curator`, `script_writer`, `script_store`, `scene_builder`, `youtube_title`), `services/media/` (5: `image_prompts`, `image_generator`, `audio_generator`, `music_selector`), `services/audio/` (5: `voice_generator`, `openrouter_tts`, `voice_cache`, `audio_shaper`), `services/video/` (7: `frame_geometry`, `effects`, `subtitles`, `openrouter_video_generator`, `video_models_probe`, `composer`). |
| 28 | **`youtube_and_control_plane_services`** (`architecture`) | All **24 modules** across `services/youtube/` (6: `scopes`, `auth`, `oauth_connect`, `playlist_manager`, `uploader`), `services/control_plane/` (9: `routing_presets`, `effective_config`, `channel_discovery`, `channel_playlists`, `graph_inspector`, `run_registry`, `setup_status`, `studio_status`, `vertical_cost_estimator`), `services/observability/run_trace.py`, `services/storage/` (`channel_credentials`, `metadata_store`), and `app/utils/` (8: `checkpoint`, `openrouter`, `openrouter_pricing`, `audio_options`, `long_scene_options`, `parallel`, `retry`, `run_cleanup`). |
| 29 | **`runpod_and_compute_hub_modules`** (`architecture`) | All **18 modules** across `services/runpod/` (6: `api_client`, `batch_planner`, `producer_bridge`, `r2_mailbox`, `watchdog`), `services/compute_hub/` (4: `models`, `client`, `llm_hook`), and `services/studio_media/` (8: `protocol`, `router`, `api`, `openrouter`, `colab_hub`, `comfyui`, `comfyui_client`, `placeholder`). |
| 30 | **`codebase_module_dependency_tree`** (`tree`) | Complete repository module hierarchy: `app/cli`, `app/control_api`, `app/scheduler`, `app/pipelines`, all **16** `app/services/*` packages, `app/core`, `app/utils`, `app/configs/*.yaml`, `client/src/`, `config/`, `docker/`, `notebooks/`, and `harness/`. |

---

## Complete 30-Diagram Inventory & 9-Domain Explainer Grouping

Count check: **3 + 4 + 4 + 3 + 3 + 4 + 2 + 4 + 3 = 30 diagrams** across **9 Domain Explainers** (every Explainer ≤ 4 native diagrams per Archify's strict limit).

| Domain / Explainer HTML | Included Diagrams (30 total) | Key Cross-Diagram Drilldowns |
|---|---|---|
| **1. Overview & Control**<br/>`explainer_overview.html` (3) | `system_overview` (`architecture`)<br/>`control_plane_and_state` (`architecture`)<br/>`backend_request_sequence` (`sequence`) | `system_overview` is the root hub drilling into all major subsystem hubs (`control_plane_and_state`, `distributed_gpu_topology`, `storage_engines_and_persistence`, `studio_catalog_and_media`, `channel_isolation_and_secrets`, `frontend_pwa_and_landing_architecture`, `codebase_module_dependency_tree`) + the 3 pipelines. |
| **2. Video Pipelines**<br/>`explainer_pipelines.html` (4) | `shorts_pipeline_flow` (`workflow`)<br/>`longform_pipeline_flow` (`workflow`)<br/>`movie_pipeline_flow` (`workflow`)<br/>`pipeline_execution_lifecycle` (`lifecycle`) | `movie_pipeline_flow` drills into `langgraph_workflow_tracker`, `cinema_services_internals`, `production_harness_and_qc_modules`, `universe_and_canon_subsystem`. `shorts`/`long` drill into `content_media_video_audio_services`. All 3 link to `pipeline_execution_lifecycle`. |
| **3. Agentic Cinema & Casting**<br/>`explainer_cinema_agentic.html` (4) | `langgraph_workflow_tracker` (`workflow`)<br/>`casting_room_and_plot_mandates` (`workflow`)<br/>`director_critic_and_reedit_loop` (`workflow`)<br/>`sequel_memory_and_release_gate` (`workflow`) | `langgraph_workflow_tracker` drills into `casting_room_and_plot_mandates`, `director_critic_and_reedit_loop`, `production_harness_and_qc_modules`. `parentHref` → `movie_pipeline_flow.html`. |
| **4. Cinema, Harness & Universe Modules**<br/>`explainer_cinema_and_harness_modules.html` (3) | `cinema_services_internals` (`architecture`) [NEW]<br/>`production_harness_and_qc_modules` (`architecture`) [NEW]<br/>`universe_and_canon_subsystem` (`architecture`) [NEW] | Each links up to `movie_pipeline_flow.html` and sideways to `storage_engines_and_persistence.html` / `runpod_and_compute_hub_modules.html`. |
| **5. Content, Media, YouTube & Control Services**<br/>`explainer_content_and_media_services.html` (3) | `content_media_video_audio_services` (`architecture`) [NEW]<br/>`youtube_and_control_plane_services` (`architecture`) [NEW]<br/>`runpod_and_compute_hub_modules` (`architecture`) [NEW] | Links to `shorts_pipeline_flow`, `longform_pipeline_flow`, `channel_isolation_and_secrets`, `distributed_gpu_topology`, and `storage_engines_and_persistence`. |
| **6. Compute, Models & Voice**<br/>`explainer_compute_and_models.html` (4) | `distributed_gpu_topology` (`architecture`)<br/>`runpod_batch_lifecycle` (`lifecycle`)<br/>`ai_storytelling_matrix` (`dataflow`)<br/>`unified_voice_and_pricing_routing` (`dataflow`) | `distributed_gpu_topology` drills into `runpod_batch_lifecycle`, `runpod_and_compute_hub_modules`, and `unified_voice_and_pricing_routing`. |
| **7. Channel Isolation & Farmer**<br/>`explainer_channels_and_farmer.html` (2) | `channel_isolation_and_secrets` (`architecture`)<br/>`scheduler_and_farmer_architecture` (`architecture`) | Drills into `shorts_pipeline_flow`, `youtube_and_control_plane_services`, and `storage_engines_and_persistence`. |
| **8. Databases, Storage Engines & Catalog**<br/>`explainer_storage_and_ui.html` (4) | `storage_and_database_schema` (`erd`)<br/>`storage_engines_and_persistence` (`architecture`) [NEW]<br/>`studio_catalog_modules` (`architecture`) [NEW]<br/>`studio_catalog_and_media` (`architecture`) | `studio_catalog_and_media` drills into `storage_and_database_schema` (14 tables) and `studio_catalog_modules`. `storage_engines_and_persistence` drills into `storage_and_database_schema`, `assets_and_media_routing`, and `channel_isolation_and_secrets`. |
| **9. Files, Repo Tree & Frontend**<br/>`explainer_files_and_frontend.html` (3) | `assets_and_media_routing` (`tree`)<br/>`codebase_module_dependency_tree` (`tree`) [NEW]<br/>`frontend_pwa_and_landing_architecture` (`architecture`) | `frontend_pwa_and_landing_architecture` drills into `backend_request_sequence`. `parentHref` → `system_overview.html`. |

---

## Proposed Changes

### Component 1: Pilot Validation (`system_overview` + 1 new module diagram)
1. Validate schema fields (`explanation`, `sources`, `href`, `drilldowns`, `meta.parentHref`) and run `finalize` → `story draft` → `story attach` on `system_overview` first to confirm Semantic Passport + pinned lines + drilldowns + Story playback coexist cleanly in one canonical HTML (`assets/archify/system_overview.html`).
2. Confirm `erd`/`tree` schema rules before drafting `codebase_module_dependency_tree.tree.json`.

---

### Component 2: Author the 9 New Diagrams + Enrich All 21 Existing Candidates

#### [NEW] 9 JSON specs in `assets/archify/candidates/`
- `storage_engines_and_persistence.architecture.json`
- `studio_catalog_modules.architecture.json`
- `cinema_services_internals.architecture.json`
- `production_harness_and_qc_modules.architecture.json`
- `universe_and_canon_subsystem.architecture.json`
- `content_media_video_audio_services.architecture.json`
- `youtube_and_control_plane_services.architecture.json`
- `runpod_and_compute_hub_modules.architecture.json`
- `codebase_module_dependency_tree.tree.json`

#### [MODIFY] Existing 21 JSON specs in `assets/archify/candidates/`
Add dual-layer `explanation` (plain English first + exact modules/routes/SQL tables/invariants), verified `HEAD` `sources` (`path` + exact line range checked programmatically), `href`/`drilldowns`, and `meta.parentHref`.

#### Finalize & Export Static Fallbacks
- Run `archify finalize <type> <candidate.json> assets/archify/<slug>.html --repo-root . --quality <showcase|standard> --out-dir assets/archify/review-v2/<slug> --json` (using `standard` for `storage_and_database_schema.erd.json`, `showcase` for the other 29).
- Export dark-theme static fallback SVGs for the **9 new diagrams** into `assets/svg_files/` (`21 → 30` SVGs total).

---

### Component 3: 30 Guided Story Walkthroughs (`assets/archify/stories/*.story.json`)

#### [NEW] 30 Story brief JSON files
For every diagram:
1. Run `archify story draft assets/archify/<slug>.html assets/archify/stories/<slug>.story.json --json`.
2. Author a complete `version: 2` Story brief with `title`, `intro`, `outro`, 3–6 scenes covering happy path + decisive guard/failure path, dual-layer captions/side text, valid `anchor`/`via` edge IDs, and pinned `code` excerpts (≤ 20 lines) where verified.
3. Run `archify story attach assets/archify/<slug>.html assets/archify/stories/<slug>.story.json assets/archify/<slug>.html --repo-root . --json` (after confirming non-destructive behavior in the pilot; keep clean finalized snapshots or receipts under `assets/archify/review-v2/`).

---

### Component 4: 9 Domain Explainer Pages (`assets/archify/explainers/*.archify.md` → `assets/archify/explainer_*.html`)

#### [NEW] 9 Explainer drafts + finalized HTMLs
Each Explainer carries:
- Direct conclusion + plain-English summary
- Up to 4 sticky interactive native diagrams (`@diagram <type> source=...`)
- `@steps` clicking through exact nodes/edges
- `@code` pinned repository excerpts verified against `HEAD`
- Comparison / responsibility / storage / invariant tables (`{good:}`, `{caution:}`, `{bad:}`)
- `@callout` safety invariants & `- [ ]` verification checklists

Built with:
```bash
node /home/sarakb/.gemini/config/skills/archify/bin/archify.mjs finalize explainer \
  assets/archify/explainers/<name>.archify.md \
  assets/archify/<name>.html \
  --repo-root . --browser-check --json
```

---

### Component 5: Rebuilt Branded Offline Hub (`docs/architecture_viewer.html`)

#### [MODIFY] [architecture_viewer.html](file:///home/sarakb/projects/clawupload/docs/architecture_viewer.html)
- Replaces the 3.2 MB base64-`<img>` viewer with a fast, zero-CDN, `token_fitness.py`-compliant interactive portal shell (`:root` brand tokens from `client/src/styles/tokens.css`).
- Left sidebar organized into the **9 domains** with live search filter, showing each **Domain Explainer** and all **30 interactive Story-attached diagrams** (with type badges and `NEW` markers on the 9 subsystem/storage/module additions).
- Live `<iframe id="viewer-frame" src="../assets/archify/explainer_overview.html">` + **Open Full Screen**, **Static SVG**, **Source JSON**, quick **Shortcuts Guide**, and graceful fallback message if a browser blocks `file://` iframes.

---

### Component 6: Update Cross-Links in Markdown Docs

#### [MODIFY] [README.md](file:///home/sarakb/projects/clawupload/README.md) & [SYSTEM_REFERENCE.md](file:///home/sarakb/projects/clawupload/docs/SYSTEM_REFERENCE.md)
- Update diagram counts (`21 → 30`), link all **9 Domain Explainers** and **30 interactive HTMLs** alongside the 30 static SVG previews, and point to the rebuilt [architecture_viewer.html](file:///home/sarakb/projects/clawupload/docs/architecture_viewer.html) hub.

---

### Component 7: Consolidate `.cursor/` → `.agents/` + Auto-Doc-Sync Rule

> [!NOTE]
> **Cursor IDE auto-discovery note:** Cursor natively auto-loads `.cursor/rules/*.mdc` and `.cursor/hooks.json`, while Antigravity/Codex/universal agents read `AGENTS.md` and `.agents/`. Removing `.cursor/` makes **`.agents/`** the single universal home for every agent, and `AGENTS.md` routes all agents (including Cursor) directly to `.agents/rules/`, `.agents/skills/`, and `.agents/hooks.json`.

#### [MOVE] `.cursor/` → `.agents/` (and `[DELETE] .cursor/`)
- `.cursor/rules/*.mdc` (**18** files) → `.agents/rules/*.mdc`
- `.cursor/skills/*` (**9** unique skills: `cinema-continuity`, `cinema-episode-craft`, `cinema-showrunner`, `dashboard-design`, `interaction-design`, `motion-design`, `movie-universe-tdd`, `studio-catalog-tdd`, `verify-pipeline`) → `.agents/skills/*`
- `.cursor/skills/tdd/` (differs from existing `.agents/skills/tdd/`) → preserve repo-specific ClawUpload notes as `.agents/skills/clawupload-tdd/` (no silent overwrite of either `tdd` skill)
- `.cursor/plans/*.plan.md` (**14** historical plans) → `.agents/plans/*.plan.md`
- `.cursor/hooks.json` → `.agents/hooks.json`
- Delete `.cursor/` directory and remove obsolete `.cursorignore` (it only contained `.cursor/plans/*`).
- Zero Python runtime files in `app/` reference `.cursor/` (verified via repo-wide grep).

#### [MODIFY] All repo references from `.cursor/` → `.agents/`
- [AGENTS.md](file:///home/sarakb/projects/clawupload/AGENTS.md) (lines 10, 22, 23 + new Auto-Doc-Sync Context Pointer & Pre-Commit Gate bullet — minimal, single source of truth, zero duplication)
- [init.sh](file:///home/sarakb/projects/clawupload/harness/init.sh) (`mkdir -p .agents/rules`, `mkdir -p .agents/skills`)
- [harness/README.md](file:///home/sarakb/projects/clawupload/harness/README.md)
- [AGENT_ROUTING.md](file:///home/sarakb/projects/clawupload/harness/state/AGENT_ROUTING.md)
- [PLAN_INDEX.md](file:///home/sarakb/projects/clawupload/harness/state/PLAN_INDEX.md) (all 14 `../../.cursor/plans/...` links → `../../.agents/plans/...`)
- [progress.md](file:///home/sarakb/projects/clawupload/harness/state/progress.md)
- [phases.json](file:///home/sarakb/projects/clawupload/harness/state/phases.json)
- [PRODUCT_LENS.md](file:///home/sarakb/projects/clawupload/docs/PRODUCT_LENS.md)

#### [MODIFY] `.agents/rules/07-clawupload-documentation.mdc` (moved from `.cursor/rules/`)
Following `.agents/skills/writing-for-agents/SKILL.md`, clean up stale references (`html_utils` typos, `.cursor/plans/*` → `.agents/plans/*`) and make it the **authoritative rule** for ClawUpload documentation + automatic sync whenever the system progresses:
- **Always-sync trigger ("Documentation Sync Rule"):** Any task that adds, removes, renames, or materially changes a module, service, SQL table/migration, storage path, API route, CLI command, AI model/routing preset, LangGraph node/gate, or frontend screen **must** update the matching docs before finishing.
- **Change → Doc Sync Matrix** (one-place lookup table):
  - New/changed SQL table or migration (`studio_catalog/migrations/*`) → `storage_and_database_schema.erd.json`, `storage_engines_and_persistence.architecture.json`, `explainer_storage_and_ui.archify.md`, `docs/studio_catalog_schema.md`, `README.md`.
  - New/changed storage engine, cache, DB, or channel file → `storage_engines_and_persistence.architecture.json`, `assets_and_media_routing.tree.json`, `explainer_storage_and_ui.archify.md`.
  - New/changed module in `app/services/*`, `app/core/*`, `app/utils/*` → its owning module diagram (`cinema_services_internals`, `production_harness_and_qc_modules`, `universe_and_canon_subsystem`, `content_media_video_audio_services`, `youtube_and_control_plane_services`, `runpod_and_compute_hub_modules`, or `studio_catalog_modules`) + `codebase_module_dependency_tree.tree.json` + matching Explainer.
  - New/changed pipeline, LangGraph node, gate, or Casting Room rule → matching workflow diagram (`shorts`/`longform`/`movie`/`langgraph`/`casting_room`/`director_critic`/`sequel_memory`) + its Story brief + `explainer_pipelines` / `explainer_cinema_agentic`.
  - New/changed AI model, RunPod stage, Colab tier, voice engine, or routing preset → `unified_voice_and_pricing_routing`, `ai_storytelling_matrix`, `distributed_gpu_topology`, `explainer_compute_and_models`, and `README.md` Section 5.
  - New/changed frontend screen, route, or landing feature → `frontend_pwa_and_landing_architecture`, `explainer_files_and_frontend`.
  - New/removed diagram or Explainer → `docs/architecture_viewer.html` sidebar entry + `assets/svg_files/<slug>.svg` fallback + `README.md` + `docs/SYSTEM_REFERENCE.md`.
- **Sync procedure & completion criterion:** Re-verify changed `HEAD` source line ranges → `finalize` diagram (`--repo-root .`) → re-attach Story if nodes/edges changed → re-finalize affected Domain Explainer (`--browser-check`) → export static fallback SVG → confirm `token_fitness.py`, `client_fitness.py`, and relative link checks pass.
- **Storage rule:** Generated Archify HTML bundles live flat in `assets/archify/` (same-directory `file://` drilldowns, outside `token_fitness.py`'s `docs/**/*.html` scan).

**Explicit Non-Goals:**
- Zero changes to `app/` backend or `client/` React PWA routes (leaving `WorkflowsScreen.tsx` untouched per your offline-only choice).
- Zero edits to `harness/sensors/*.py` logic (only updating `.cursor/` path references in `harness/init.sh`, `harness/README.md`, and `harness/state/*`).
- Zero committed `.mp4`, `.webm`, or `.pptx` binaries.
- Do not touch `topics/shorts_TOPICSDIGEST.txt`.

---

## Execution Order (Pilot-First + Parallel Authoring)

1. **Consolidate `.cursor/` → `.agents/` first** (so all rules/skills are in their final home before building docs): move `rules/`, `skills/` (preserving `.cursor/skills/tdd/` as `.agents/skills/clawupload-tdd/`), `plans/`, `hooks.json`; delete `.cursor/` & `.cursorignore`; update all references (`AGENTS.md`, `harness/init.sh`, `harness/README.md`, `harness/state/*`, `docs/PRODUCT_LENS.md`); upgrade `.agents/rules/07-clawupload-documentation.mdc` with the Auto-Doc-Sync rule + 2-line hook in `AGENTS.md`.
2. **Pilot:** Validate `system_overview` enrichment + `finalize` + `story attach` coexistence + verify `erd`/`tree` schemas.
3. **Author 9 new candidates + enrich existing 21 candidates** in parallel batches by domain (programmatically verify every `HEAD` source path and line range).
4. **Finalize all 30 native diagrams** (serialized per output directory) + export 9 new static fallback SVGs (`30` total).
5. **Draft & attach all 30 Story briefs** (`story draft` → author → `story attach`).
6. **Author & finalize all 9 Domain Explainers** (`finalize explainer --repo-root . --browser-check`).
7. **Rebuild `docs/architecture_viewer.html`** + update `README.md` and `docs/SYSTEM_REFERENCE.md`.
8. **Verify everything** (confirm zero active `.cursor/` refs remain + automated sensors + link checker + Playwright/browser visual spot-checks on the hub, Explainers, new storage/module diagrams, and Story playback) and deliver `walkthrough.md`.

---

## Verification Plan

### Automated Checks
- Verify all 30 candidate JSONs parse cleanly and every `sources` entry (`path`, line range) exists in committed `HEAD`.
- All 30 `archify finalize` receipts + all 9 `finalize explainer --browser-check` receipts pass.
- `python3 harness/sensors/token_fitness.py` and `python3 harness/sensors/client_fitness.py` pass.
- Link integrity script verifies every relative link across `docs/architecture_viewer.html`, `README.md`, `docs/SYSTEM_REFERENCE.md`, and same-directory `href`/`drilldowns`/`parentHref` links inside `assets/archify/`.
- `ls assets/svg_files/*.svg | wc -l` == `30`.

### Visual / Manual Verification
- Open `docs/architecture_viewer.html` via `file://` in Chromium/Playwright and capture screenshots confirming:
  - Live `explainer_overview.html` & `explainer_storage_and_ui.html` render interactively, `@steps` illuminate nodes, `@code` shows pinned excerpts.
  - `system_overview.html` opens Semantic Passport with dual-layer plain-English + technical details + pinned code lines, drills down into `storage_engines_and_persistence.html` and back, and plays Story chapters.
  - `storage_engines_and_persistence.html`, `studio_catalog_modules.html`, `cinema_services_internals.html`, and `codebase_module_dependency_tree.html` render cleanly with zero overlaps or console errors.
