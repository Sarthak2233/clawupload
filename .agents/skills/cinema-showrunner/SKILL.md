---
name: cinema-showrunner
description: Workflow for beat sheet and shot planning modules (services/cinema) and NL brief intake.
---

# Cinema showrunner workflow

1. Duration budgeter runs before any LLM call (`compute_budget`).
2. **NL intake:** `CreativeBrief` → `compile_creative_brief` → `ProductionSpec` (CLI `--brief` or `produce --brief`).
3. Beat sheet: `build_beat_sheet` uses `cinema_beat_sheet` prompts; fallback stub when LLM unavailable. Validate with `beat_sheet_schema`.
4. Shot planner consumes budget + beat sheet; carries `shot_type`, `camera_movement`, `lighting` into shot_list.
5. Planning QC (`run_planning_qc`) + `production_manifest.json` + optional `screenplay.md` export.
6. `ProductionDirector` writes `approvals.json`; render requires Story (and CanonRefs/Picture when configured).
7. Visuals via `CapabilityResolver` → `ModelRouter` / `CLAWUPLOAD_CINEMA_VISUAL_BACKEND`.
8. Add tests without mocking budgeter or continuity logic; mock only external LLM/HTTP.