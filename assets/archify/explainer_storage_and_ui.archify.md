# Where does every byte live across SQLite, files, caches, and cloud transit? {#storage-overview}

ClawUpload runs zero external database servers. Persistent metadata lives in two local SQLite DBs (`clawupload_studio.db` and `cinema_graph.db`), scoped JSON/YAML/CSV files, secret-free JSONL traces, and temporary R2/Drive transit mailboxes.

- `output/clawupload_studio.db` holds **14** tables across **3** SQL migrations (`001`–`003`).
- `output/cinema_graph.db` stores LangGraph checkpoints; `graph_inspector.py` uses 4-tier read-only fallback.
- Tests isolate the catalog with `memory://` or `CLAWUPLOAD_CATALOG_DSN` so live DBs stay clean (`0` rows).
- All callers import the catalog through `services.studio_catalog.api` only.

@answer scope="All 14 SQLite tables · cinema_graph.db · file caches · R2 · LocalMailbox"
@meta locale=en feedback_links=false repo_url="git@github-personal:Sarthak2233/clawupload.git" repo_revision="a9f460ec9e84c4d3c485b84dad8012c1f3de9a83" repo_link_mode=local-only

@source conn_src title="SQLite catalog DSN" path=app/services/studio_catalog/backends/sqlite/connection.py lines=1:18
@source facade_src title="studio_catalog public API" path=app/services/studio_catalog/api.py lines=1:18
@source ckpt_src title="PipelineCheckpoint paths" path=app/utils/checkpoint.py lines=1:18

## All storage engines & fallback behavior {#engines-panel}

@diagram architecture id=eng-arch source=candidates/storage_engines_and_persistence.architecture.json title="All Storage Engines, Databases, Caches & Cloud Transit"

| Store | Location | Owner / Fallback |
| --- | --- | --- |
| Studio Catalog DB | `output/clawupload_studio.db` | 14 tables; `memory://` in tests {good:Clean} |
| LangGraph Checkpoints | `output/cinema_graph.db` | `sqlite_ro -> locked -> trace -> disk` |
| Studio State | `output/studio_state.json` | `core/state.py` global toggles |
| Run Traces | `output/traces/<pipe>/<run_id>/events.jsonl` | 8 event types, secret-free |
| Voice Cache | `output/channels/<CH>/voice_cache` | Fallback `output/voice_cache` |
| Pipeline Checkpoint | `temp/channels/<CH>/run_state.json` | Fallback `temp/run_state.json` |

@code id=ckpt-code source=ckpt_src language=python

## Complete 14-table SQLite schema (ERD) {#erd-panel}

@diagram erd id=cat-erd source=candidates/storage_and_database_schema.erd.json title="Complete Studio Catalog SQLite Schema (All 14 Tables)"

@code id=conn-code source=conn_src language=python

## Inside `app/services/studio_catalog/` (29 modules) {#cat-mods-panel}

@diagram architecture id=catmod-arch source=candidates/studio_catalog_modules.architecture.json title="Studio Catalog Modules & Repositories"

@code id=facade-code source=facade_src language=python

## Catalog boundary & `studio_media` spine {#cat-spine-panel}

@diagram architecture id=catspine-arch source=candidates/studio_catalog_and_media.architecture.json title="Studio Catalog, studio_media Spine & 9 Fitness Sensors"

## Storage hygiene checklist {#stor-checks}

- [ ] Import catalog only via `services.studio_catalog.api`.
- [ ] Keep `output/clawupload_studio.db` at `0` catalog rows after running pytest.
- [ ] Confirm `LocalMailbox` degrades to `writable=False` on `PermissionError`.
- [ ] Keep R2 objects temporary (`cleanup_remote=True`, 10 GB free tier).
