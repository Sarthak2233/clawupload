---
name: Studio Catalog Simplified
overview: "HISTORICAL (S1 complete): studio_catalog package layout and schema docs. M3–M5 completion is NOT defined by todos s3/s4 below—see harness/state/phases.json acceptance_met/acceptance_remaining and docs/movie_engine.md."
todos:
  - id: s1-schema-doc
    content: Add docs/studio_catalog_schema.md + studio_catalog/README.md (ER diagram, per-table when-rows-appear, DSN/pluggable backends)
    status: completed
  - id: s1-split-sqlite
    content: Split catalog_sqlite.py into backends/sqlite/repos/* + thin SqliteStudioCatalog assembler
    status: completed
  - id: s1-consolidate-app
    content: Move publish_reuse and cinema_catalog/cinema_reuse into studio_catalog/application/{publish,cinema}/ with backward re-exports
    status: completed
  - id: s1-dsn-factory
    content: Implement backends.from_dsn (sqlite, memory); refactor get_studio_catalog and CLI stats to avoid Sqlite leaks
    status: completed
  - id: s1-verify
    content: Update studio-catalog.mdc globs; run pytest + harness/verify.sh
    status: completed
  - id: s3-movie-spine
    content: "After S1: implement M3 acceptance (orchestrator, visuals mock, composer path, mp4, cinema ingest) per phases.json"
    status: completed
  - id: s4-s5-control-polish
    content: M4 Control API/UI lockstep; M5 adapter and docs; mark phases done only on acceptance
    status: completed
isProject: false
---

# Studio catalog — simplified architecture and replan

## What we are trying to achieve (north star)

ClawUpload runs **three video pipelines** (shorts, long, movie). Today, successful generations are mostly **ephemeral** (temps deleted after upload). The studio catalog adds:

1. **Remember media** — Every successful OpenRouter still/clip (and later scripts) is copied to a **content-addressed archive** and indexed so a later run can **reuse the file** instead of calling OpenRouter again.
2. **Separate concerns** — Shorts/long bookkeeping (`publish_*`) stays separate from movie episodic bookkeeping (`cinema_*`), but **one physical file per hash** (`media_blobs`).
3. **Movie universe** — Canon lives in [`universes/`](universes/); the DB only **indexes** universes/series/runs for query, audit, and cross-pipeline flashback.
4. **Swap the database later** — App code talks to **`StudioCatalogPort`** only; SQL lives in one backend package (SQLite now). Change `CLAWUPLOAD_CATALOG_DSN` → new adapter, same domain models.

**Explicit non-goals for the catalog:** replace [`topics/`](topics/), replace [`output/voice_cache/`](output/voice_cache/), or merge shorts/long pipeline control flow.

```mermaid
flowchart TB
  subgraph disk [On disk source of truth]
    Topics[topics and playlists YAML]
    Univ[universes YAML]
    Blobs[output/archive/blobs]
    Voice[output/voice_cache]
  end
  subgraph db [output/clawupload_studio.db]
    Publish[publish vertical tables]
    Cinema[cinema vertical tables]
    Shared[media_blobs and bridge]
  end
  ShortsLong[shorts and long pipelines] --> Publish
  Movie[movie pipeline] --> Cinema
  Publish --> Shared
  Cinema --> Shared
  Univ --> Cinema
  Generators[image and video generators] --> Shared
```

---

## Why it feels confusing today

| Pain | Cause | Fix in this replan |
|------|--------|---------------------|
| “Where is the DB service?” | Logic split across [`studio_catalog/`](app/services/studio_catalog/), [`publish_reuse/`](app/services/publish_reuse/), [`cinema_catalog/`](app/services/cinema_catalog/), [`cinema_reuse/`](app/services/cinema_reuse/) | **Consolidate application layer** under `studio_catalog/`; old paths become re-exports |
| Huge SQLite file | All repos in [`catalog_sqlite.py`](app/services/studio_catalog/sqlite/catalog_sqlite.py) | Split into **`sqlite/repos/*.py`** (~1 repo per table group) |
| Schema only in SQL | [`001_initial.sql`](app/services/studio_catalog/migrations/001_initial.sql) is the only spec | Add human-readable **[`docs/studio_catalog_schema.md`](docs/studio_catalog_schema.md)** (tables, relationships, example rows) |
| Phases marked done early | M3–M5 were `done` while render/API incomplete | Keep **[`harness/state/phases.json`](harness/state/phases.json)** honest: M0–M2 done, **M3–M5 pending** until acceptance below |

**No DDL rename in this replan** — table names stay stable; pluggability is via **port + adapter**, not schema churn.

---

## Target folder structure (after refactor)

Single mental entry: **`app/services/studio_catalog/`**

```
app/services/studio_catalog/
  README.md                    # 1-page map (links to schema doc)
  catalog.py                   # get_studio_catalog(), reset cache, DSN factory
  ports.py                     # StudioCatalogPort + repository Protocols (unchanged idea)
  domain/
    models.py                  # optional later split: publish.py, cinema.py, blobs.py
  application/                 # NO SQL — business orchestration
    blobs.py                   # persist_to_archive, verify (from publish_reuse/blob_store)
    publish/
      canonical.py
      context.py               # PublishCatalogContext
      session.py               # publish_catalog_session
      reuse.py                 # PublishReuseService
    cinema/
      session.py               # cinema_catalog_session
      flashback.py             # CinemaReuseService
  backends/
    base.py                    # CatalogBackend protocol: connect, migrate, build_port
    sqlite/
      connection.py
      migrate.py
      catalog.py               # SqliteStudioCatalog wires repos
      repos/
        publish_runs.py
        publish_generations.py
        blobs.py
        cinema_universes.py
        cinema_runs.py
        cinema_generations.py
        cross_vertical.py
    memory/
      fake_catalog.py          # from fake_memory.py — tests
  migrations/
    001_initial.sql            # unchanged DDL
```

**Compatibility shims** (thin re-exports, then deprecate in comments):

- [`app/services/publish_reuse/*`](app/services/publish_reuse/) → `studio_catalog.application.publish.*`
- [`app/services/cinema_catalog/*`](app/services/cinema_catalog/) → `studio_catalog.application.cinema.session`
- [`app/services/cinema_reuse/*`](app/services/cinema_reuse/) → `studio_catalog.application.cinema.flashback`

Pipelines and generators keep working imports during transition.

**Universe + movie production** stay where they belong (not in the DB package):

- [`app/services/universe/`](app/services/universe/) — YAML load/sync → `cinema_universes` / `cinema_series`
- [`app/services/cinema/`](app/services/cinema/) — beat sheet, shots, continuity, visuals (no SQL)
- [`app/pipelines/movie_pipeline.py`](app/pipelines/movie_pipeline.py) — orchestration only

Layering unchanged: [`02-architecture-layering.mdc`](.cursor/rules/02-architecture-layering.mdc) — `cli` → `pipelines` → `services` → `core`.

---

## Pluggable database design

```mermaid
flowchart LR
  App[pipelines and application layer]
  Facade[get_studio_catalog]
  Factory[backends.from_dsn]
  SQLite[backends.sqlite]
  Memory[backends.memory]
  Future[backends.postgres later]
  App --> Facade
  Facade --> Factory
  Factory --> SQLite
  Factory --> Memory
  Factory -.-> Future
  SQLite --> Port[StudioCatalogPort]
  Memory --> Port
```

**Rules:**

| Rule | Detail |
|------|--------|
| DSN | `CLAWUPLOAD_CATALOG_DSN` default `sqlite:///output/clawupload_studio.db`; `memory://` for tests |
| Factory | [`catalog.py`](app/services/studio_catalog/catalog.py) parses scheme → backend module; **no** `isinstance(Sqlite…)` in CLI except optional stats command |
| Port surface | One `StudioCatalogPort` with nested repos (current [`ports.py`](app/services/studio_catalog/ports.py) is the contract) |
| Migrations | Versioned SQL under `migrations/`; harness sensor ensures applied version |
| Future Postgres | New `backends/postgres/repos/*` implementing same Protocols; blob `file_path` may become `s3://…` URI |

---

## Database schema definition (canonical)

**File:** [`app/services/studio_catalog/migrations/001_initial.sql`](app/services/studio_catalog/migrations/001_initial.sql)  
**Human doc to add:** [`docs/studio_catalog_schema.md`](docs/studio_catalog_schema.md) (duplicate this reference + ER diagram + “when rows appear”).

### Shared

| Table | Purpose | Key columns |
|-------|---------|-------------|
| `schema_migrations` | Migration version | `version`, `applied_at` |
| `media_blobs` | One row per file content (sha256) | `sha256` UNIQUE, `file_path`, `media_type`, `integrity_status` |
| `blob_origin` | Who first archived the blob | `origin_vertical` publish\|cinema, `origin_run_id`, `origin_generation_id` |

### Publish vertical (shorts / long only)

| Table | Purpose | Key columns |
|-------|---------|-------------|
| `publish_runs` | One pipeline execution | `pipeline` shorts\|long, `profile`, `channel`, `niche`, `topic`, `aspect_ratio`, `status` |
| `publish_generations` | Script / image / video_clip ledger row | `canonical_hash`, `kind`, `scope`, `reused_from_generation_id`, metadata JSON fields |
| `publish_generation_blobs` | generation ↔ blob | `generation_id`, `blob_id`, `role` |
| `publish_reuse_events` | Audit copy-on-reuse | `consumer_run_id`, `source_generation_id`, `usage_role` |

**When rows appear:** [`publish_catalog_session`](app/services/publish_reuse/session.py) creates `publish_runs`; generator hooks in [`image_generator`](app/services/media/image_generator.py) / [`openrouter_video_generator`](app/services/video/openrouter_video_generator.py) call `PublishReuseService` → `publish_generations` + `media_blobs`.

### Cinema vertical (movie only)

| Table | Purpose | Key columns |
|-------|---------|-------------|
| `cinema_universes` | Index of `universes/<id>` | `root_path`, `yaml_revision`, `default_aspect_ratio` |
| `cinema_series` | Index of `spinoffs/*.yaml` | `universe_id`, `config_path` |
| `cinema_runs` | One movie execution | `universe_id`, `premise`, `aspect_ratio`, `duration_budget_sec`, `channel`, `status` |
| `cinema_generations` | Beat/shot/asset rows | `kind`, `scene_index`, `shot_index`, `payload_json`, optional blob links |
| `cinema_generation_blobs` | cinema generation ↔ blob | same pattern as publish |
| `cinema_episodes` | Series episode index | `series_id`, `run_id`, `episode_number` |

**When rows appear:** [`UniverseRegistry.sync_to_catalog`](app/services/universe/registry.py) upserts universe/series; [`movie_pipeline`](app/pipelines/movie_pipeline.py) + cinema session creates `cinema_runs` and planning `cinema_generations`. Visual ingest (M3) adds image/clip rows same as publish pattern but in cinema tables.

### Bridge

| Table | Purpose |
|-------|---------|
| `cross_vertical_blob_use` | Movie consumed a publish blob (flashback/broll); required for audit when reusing shorts/long media in a film |

```mermaid
erDiagram
  publish_runs ||--o{ publish_generations : has
  publish_generations }o--|| media_blobs : via_publish_generation_blobs
  cinema_universes ||--o{ cinema_runs : scopes
  cinema_runs ||--o{ cinema_generations : has
  cinema_generations }o--o| media_blobs : via_cinema_generation_blobs
  publish_generations ||--o{ cross_vertical_blob_use : may_source
  cinema_generations ||--o{ cross_vertical_blob_use : may_consume
```

---

## How modules interact (two flows)

### Publish flow (shorts / long)

1. Pipeline enters **`publish_catalog_session`** → `publish_runs` + thread-local **context** (run_id, channel, aspect).
2. Per scene: generator asks **`PublishReuseService.try_reuse`** (exact `canonical_hash` + aspect policy).
3. On miss: OpenRouter → **`ingest_generated_file`** → archive path + `media_blobs` + `publish_generations` + `blob_origin`.

### Cinema flow (movie)

1. Load **YAML** from `universes/`; **sync** to `cinema_universes` / `cinema_series`.
2. **`cinema_catalog_session`** → `cinema_runs`.
3. Planning services write JSON to `output/movies/...` and mirror summaries to **`cinema_generations`** (`beat_sheet`, `shot_list`, `continuity_report`).
4. (M3) Visual + audio + composer → blobs + generations; optional **`flashback`** from publish via `cross_vertical_blob_use`.

---

## Simplified delivery milestones (maps to M0–M5)

Execute **one milestone at a time**; mark [`phases.json`](harness/state/phases.json) `done` only when acceptance passes.

| Milestone | Phases | Outcome | Acceptance |
|-----------|--------|---------|------------|
| **S0 Foundation** | M0 (done) | Port, SQLite DDL, publish session + ingest hooks | Reuse test; `verify.sh` |
| **S1 Structure** | Refactor (this replan) | Consolidated folders, schema doc, DSN factory, split repos | All imports work; 90+ tests green |
| **S2 Universe** | M2 (done) | Registry, voice matrix, catalog sync via port | Universe tests |
| **S3 Movie spine** | M3 | LLM beat sheet → visuals (mocked) → composer → mp4 + catalog ingest + CLI universe CRUD | E2E mocked test; voice matrix honored |
| **S4 Control** | M4 | FastAPI + auth + UI parity with CLI required fields | 400 on missing movie fields |
| **S5 Polish** | M5 | ComfyUI adapter, transitions, docs, resume P1 | Regression green |

**M3 done definition (simple):** user flags produce **`final.mp4`** + `manifest.json` + catalog rows for run and assets; shorts/long unchanged.

---

## Refactor implementation order (S1)

1. Add [`docs/studio_catalog_schema.md`](docs/studio_catalog_schema.md) + short [`app/services/studio_catalog/README.md`](app/services/studio_catalog/README.md).
2. Introduce `backends/sqlite/repos/` — move code from `catalog_sqlite.py` without behavior change.
3. Move `publish_reuse` → `application/publish/`; `cinema_*` → `application/cinema/`; leave re-export `__init__.py` in old packages.
4. Add `backends/from_dsn.py` (sqlite + memory); remove direct `SqliteStudioCatalog` imports from [`registry`](app/services/universe/registry.py) and CLI stats where possible (stats via port or small `CatalogStats` read-only protocol).
5. Update [`.cursor/rules/studio-catalog.mdc`](.cursor/rules/studio-catalog.mdc) globs to new paths.
6. TDD: run [`tests/test_services/test_studio_catalog.py`](tests/test_services/test_studio_catalog.py) + [`test_cinema_catalog.py`](tests/test_services/test_cinema_catalog.py); then `bash harness/verify.sh`.

**Zero-touch:** refactor touches only `studio_catalog`, `publish_reuse` shims, `cinema_catalog` shims, docs, harness — **not** shorts/long pipeline logic except import paths if needed.

---

## Publish reuse — keep simple in v1 of M3

| Tier | Status | Implementation note |
|------|--------|---------------------|
| Exact hash reuse | Implemented | [`PublishReuseService`](app/services/publish_reuse/service.py) + aspect on `publish_runs` |
| Tag pool + `reuse_ratio` slot fill | Planned M3 follow-up | Same service, new method `find_tag_pool_candidate`; config in `pipelines.yaml` `catalog.publish` |
| Script ingest on_gen | Planned M3 | Hook script save in content layer with `kind=script` |

Document in schema doc **“tier 1 only until M3 follow-up”** so expectations stay clear.

---

## What you read first (onboarding path)

1. [`docs/studio_catalog_schema.md`](docs/studio_catalog_schema.md) — tables and when they fill.
2. [`app/services/studio_catalog/README.md`](app/services/studio_catalog/README.md) — folder map + DSN.
3. [`AGENTS.md` §1.1](AGENTS.md) — what agents may edit for movie work.
4. Master feature list (unchanged): [`.cursor/plans/movie_universe_engine_b0b25096.plan.md`](.cursor/plans/movie_universe_engine_b0b25096.plan.md) — do not rewrite; this replan is the **structural** companion.