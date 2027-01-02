---
name: cinema-continuity
description: Continuity supervisor and review-only gate before render.
---

# Cinema continuity

1. `continuity_report.json` is required for every movie run.
2. `--review-only` stops after beat sheet, shot list, continuity report, `screenplay.md`, and `approvals.json`.
3. Fail status blocks full render path.
4. **Approvals:** `Story` blocks render by default; `CanonRefs` pending in `full` mode; lite skips CanonRefs when character YAML lists `reference_images`.
5. **Pairing:** use `CapabilityResolver` / `GET /v1/studio/capabilities` before promising `full` mode; ComfyUI requires `COMFYUI_BASE_URL` + `COMFYUI_WORKFLOW_STILL_JSON`.
6. Operator: `movie approve` then `movie resume` (no auto-run after approve).