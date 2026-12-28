# Studio capability matrix

Filmmaking stage × **observed** repo state (see [`movie_engine.md`](movie_engine.md)). Reflects M6 production harness, M7 VCE pairing, and `studio_media` consolidation.

| Stage | Publish (Shorts/Long) | Cinema (Movie) | Harness (M6) |
|-------|---------------------|----------------|--------------|
| **Creative direction** | Channel/niche/topic | Universe bible, premise, `style_prefix` | `compile_creative_brief` → `ProductionSpec` |
| **Screenwriting** | `script_short_idea`, `script_long` + LLM | `cinema_beat_sheet` + `build_beat_sheet` (LLM w/ stub fallback) | Act structure in beat JSON schema |
| **Storyboarding** | Scene builder | `build_shot_list` (per-beat shots) | Shot types from beat sheet when present |
| **Cinematography** | `scene_visual_prompt` template | `cinema_cinematography` prompts on shots | Camera/movement fields → visual prompts |
| **Character continuity** | N/A | `audit_continuity`, outfits, cinema reuse | QC + continuity reviewer hooks |
| **Scene production** | Image/video generators | Placeholder or `studio_media` backends | `resolve_visual_backend`, OpenRouter + optional ComfyUI |
| **Sound design** | XTTS/gTTS, optional music | Narrator concat; dialogue TTS **planned** (M3) | Sound stage in production manifest |
| **Editing / grading** | `composer.create_video` | Shared composer; cinema_shots **planned** | Cut checkpoint in manifest |
| **QC / evaluation** | Checkpoint stages | Continuity pass/fail | `qc_report.json`, duration/pacing sensors |
| **Checkpoint / resume** | Rich shorts/long resume | `movie resume` / `--resume --run-id` after approvals | `PipelineCheckpoint` + `approvals.json` stages |
| **Script / canon approvals** | N/A | `Story` / `CanonRefs` / `Board` / `Picture` gates | `movie approve`, Control API approve, client Cinema |
| **Continuity pairing** | N/A | `off` / `lite` / `full` + ComfyUI health | `CapabilityResolver`, `GET /v1/studio/capabilities` |
| **Human UX** | CLI flags | `--review-only`, `screenplay.md` export | NL `--brief` / `--brief-file` |

**Legend:** *Shipped* = used in default runs without extra env. *Partial* = stub or planning-only. *Planned* = in `phases.json` `acceptance_remaining`.