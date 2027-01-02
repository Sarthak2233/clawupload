# Which internal modules power Cinema, the Harness, and Universes? {#cinema-mods-overview}

Three service packages implement Cinema end-to-end: `services/cinema/` (22 modules), `services/production_harness/` (16 modules including `qc/`), and `services/universe/` (8 modules).

- `services/cinema/` owns storytelling, shot planning, continuity, assembly, patching, and cost gates.
- `services/production_harness/` owns director orchestration, LangGraph graphs, approvals, and QC/repair.
- `services/universe/` owns `story_mode`, canon registry, portraits, location plates, and voice seeds.
- Note: `universe/registry.py` stores `story_mode` in `universes/<U>/universe.yaml`, while `memory.py` uses `output/universes/<U>/memory.json`.

@answer scope="services/cinema/ (22) · services/production_harness/ (16) · services/universe/ (8)"
@meta locale=en feedback_links=false repo_url="git@github-personal:Sarthak2233/clawupload.git" repo_revision="a9f460ec9e84c4d3c485b84dad8012c1f3de9a83" repo_link_mode=local-only

@source shot_src title="DoP shot planner" path=app/services/cinema/shot_planner.py lines=1:18
@source dir_src title="Production director runner" path=app/services/production_harness/director.py lines=1:18
@source uni_src title="Universe canon schema" path=app/services/universe/schema.py lines=1:18

## Inside `app/services/cinema/` (22 modules) {#cinema-pkg}

@diagram architecture id=cin-arch source=candidates/cinema_services_internals.architecture.json title="Cinema Services Internals (22 Modules)"

@code id=shot-code source=shot_src language=python

## Inside `app/services/production_harness/` (16 modules + `qc/`) {#harness-pkg}

@diagram architecture id=hrn-arch source=candidates/production_harness_and_qc_modules.architecture.json title="Production Harness & QC Modules"

@code id=dir-code source=dir_src language=python

## Inside `app/services/universe/` (8 modules + canon files) {#uni-pkg}

@diagram architecture id=uni-arch source=candidates/universe_and_canon_subsystem.architecture.json title="Universe & Canon Subsystem"

| Layer | Directory / File | Responsibility |
| --- | --- | --- |
| Canon YAML & assets | `universes/<U>/` | `universe.yaml` (`story_mode`), portraits, location plates, voice seeds. |
| Runtime memory | `output/universes/<U>/memory.json` | Episode continuity state read by `memory.py`. |
| Run artifacts | `output/movies/<U>/<run_id>/` | 11 JSON/MD artifacts, `edit_notes_v*.json`, `final.mp4`. |

@code id=uni-code source=uni_src language=python

## Checklist when modifying Cinema modules {#cin-mod-checks}

- [ ] Keep `services/cinema/` free of upward imports into `pipelines/` or `control_api/`.
- [ ] Update `cinema_services_internals.architecture.json` whenever adding or renaming a module.
- [ ] Preserve `director_camera_mode=True` (`zoom_ratio=0.0`) defaults in `movie_assembler.py`.
- [ ] Sync `universe_and_canon_subsystem.architecture.json` if `universe.yaml` fields change.
