---
name: Catalog Import Cleanup
overview: Remove all shim packages and duplicate backend paths; consolidate under `services.studio_catalog` with a single public barrel (`api.py`) that pipelines, generators, tests, and docs import from—then delete redundant directories.
todos:
  - id: add-api-barrel
    content: Create studio_catalog/api.py with __all__ public exports; slim __init__.py
    status: completed
  - id: merge-fake-backend
    content: Inline fake_memory into backends/memory/fake_catalog.py; delete fake_memory.py
    status: completed
  - id: rewire-imports
    content: Update pipelines, generators, registry, CLI, control_api, tests to import from studio_catalog.api only
    status: completed
  - id: delete-shims
    content: Remove publish_reuse/, cinema_catalog/, cinema_reuse/, studio_catalog/sqlite/ directories
    status: completed
  - id: governance-docs
    content: Update AGENTS.md §1.1, phases.json touches, studio-catalog.mdc, README + schema doc
    status: completed
  - id: catalog-import-guard
    content: Extend catalog_fitness.py to fail on banned legacy import strings outside studio_catalog
    status: completed
  - id: verify
    content: Run pytest + harness/verify.sh
    status: completed
isProject: false
---

# Studio catalog — single-import cleanup

## Problem today

The refactor left **three parallel “homes”** for the same logic:

| Redundant surface | What it actually is |
|-------------------|---------------------|
| [`app/services/publish_reuse/`](app/services/publish_reuse/) (6 files) | Re-exports only → `studio_catalog/application/publish/` |
| [`app/services/cinema_catalog/`](app/services/cinema_catalog/) | Re-exports → `application/cinema/session.py` |
| [`app/services/cinema_reuse/`](app/services/cinema_reuse/) | Re-exports → `application/cinema/flashback.py` |
| [`app/services/studio_catalog/sqlite/`](app/services/studio_catalog/sqlite/) | Re-exports → `backends/sqlite/` |
| [`fake_memory.py`](app/services/studio_catalog/fake_memory.py) + [`backends/memory/fake_catalog.py`](app/services/studio_catalog/backends/memory/fake_catalog.py) | Fake impl in one file, pointless indirection in the other |

**Consumers still on old paths** (grep):

- [`shorts_pipeline.py`](app/pipelines/shorts_pipeline.py), [`long_video_pipeline.py`](app/pipelines/long_video_pipeline.py) → `publish_reuse.session`
- [`image_generator.py`](app/services/media/image_generator.py), [`openrouter_video_generator.py`](app/services/video/openrouter_video_generator.py) → `publish_reuse.context` / `service`
- Tests → mix of `publish_reuse`, `cinema_catalog`, `cinema_reuse`, `fake_memory`, `sqlite.catalog_sqlite`

That matches your instinct: **re-import layers add mental overhead without adding capability**.

## Target structure (one package, one public door)

```mermaid
flowchart TB
  subgraph consumers [Pipelines CLI generators tests API]
    P[shorts long movie pipelines]
    G[image and video generators]
  end
  subgraph public [Single import surface]
    API[studio_catalog.api]
  end
  subgraph internal [Implementation only]
    APP[application publish and cinema]
    BE[backends sqlite and memory]
    DOM[domain and ports]
  end
  P --> API
  G --> API
  API --> APP
  API --> BE
  APP --> DOM
  BE --> DOM
```

**Rule:** Application code outside `studio_catalog` imports catalog behavior **only** from:

```python
from services.studio_catalog.api import (
    get_studio_catalog,
    reset_studio_catalog_cache,
    publish_catalog_session,
    PublishReuseService,
    PublishCatalogContext,
    get_publish_catalog_context,
    cinema_catalog_session,
    cinema_catalog_enabled,
    CinemaReuseService,
    scene_visual_hash,
    file_sha256,
    persist_to_archive,
    verify_blob,
    FakeStudioCatalog,
    SqliteStudioCatalog,
)
```

Inside `studio_catalog`, code uses **relative deep imports** (`application.*`, `backends.*`) — no barrel from internal modules back through `api`.

**Not exported via barrel (internal / tests only):** `connect`, `migrate`, `catalog_from_dsn` — tests that need SQLite files import from `services.studio_catalog.backends.sqlite.connection` etc., or we add `api` test helpers only if you want zero deep imports in tests (optional: add `open_sqlite_catalog(dsn)` to `api.py` for tests).

## Implementation steps

### 1. Add [`app/services/studio_catalog/api.py`](app/services/studio_catalog/api.py)

- Re-export the stable public symbols listed above (explicit `__all__`).
- Document in one module docstring: *“Only supported import path for catalog from pipelines/generators.”*
- Update [`app/services/studio_catalog/__init__.py`](app/services/studio_catalog/__init__.py) to re-export `api` symbols for `from services.studio_catalog import get_studio_catalog` convenience (optional duplicate of barrel — prefer documenting **`api` as canonical** and keep `__init__` minimal: only `get_studio_catalog` + `reset_studio_catalog_cache`).

### 2. Merge fake backend into one file

- Move body of [`fake_memory.py`](app/services/studio_catalog/fake_memory.py) into [`backends/memory/fake_catalog.py`](app/services/studio_catalog/backends/memory/fake_catalog.py) (delete forward import).
- Delete `fake_memory.py`.
- Export `FakeStudioCatalog` and `as_port` from `api.py` if tests still need `as_port`.

### 3. Rewire all consumers to `api`

| File | Change |
|------|--------|
| [`shorts_pipeline.py`](app/pipelines/shorts_pipeline.py), [`long_video_pipeline.py`](app/pipelines/long_video_pipeline.py) | `from services.studio_catalog.api import publish_catalog_session` |
| [`image_generator.py`](app/services/media/image_generator.py), [`openrouter_video_generator.py`](app/services/video/openrouter_video_generator.py) | `PublishReuseService`, context getters from `api` |
| [`movie_pipeline.py`](app/pipelines/movie_pipeline.py) | `cinema_catalog_session`, `cinema_catalog_enabled`, `get_studio_catalog` from `api` |
| [`universe/registry.py`](app/services/universe/registry.py) | `get_studio_catalog` from `api` (already uses `catalog.py` — align to `api`) |
| [`cli/main.py`](app/cli/main.py), [`control_api/main.py`](app/control_api/main.py) | `get_studio_catalog` from `api` |
| [`tests/test_services/test_studio_catalog.py`](tests/test_services/test_studio_catalog.py), [`test_cinema_catalog.py`](tests/test_services/test_cinema_catalog.py) | All catalog imports via `api` + backends paths only where testing migration/SQLite path resolution |

No behavior changes — import path only.

### 4. Delete redundant packages and shims

Remove directories/files entirely (after step 3 compiles):

- `app/services/publish_reuse/` (whole tree)
- `app/services/cinema_catalog/` (whole tree)
- `app/services/cinema_reuse/` (whole tree)
- `app/services/studio_catalog/sqlite/` (whole tree — use `backends/sqlite/` only)

### 5. Governance and docs (no more “legacy paths”)

| Artifact | Update |
|----------|--------|
| [AGENTS.md §1.1](AGENTS.md) | Remove `app/services/publish_reuse/**` from carve-out; single line: catalog = `studio_catalog` only |
| [`harness/state/phases.json`](harness/state/phases.json) M0 `touches` | Drop `publish_reuse/`; keep `studio_catalog/` |
| [`.cursor/rules/studio-catalog.mdc`](.cursor/rules/studio-catalog.mdc) | Globs: `studio_catalog/**`, `docs/studio_catalog_schema.md`; remove `publish_reuse`, `cinema_catalog`, `cinema_reuse` |
| [`studio_catalog/README.md`](app/services/studio_catalog/README.md) | Replace “legacy re-exports” with **“Import from `services.studio_catalog.api` only”** |
| [`docs/studio_catalog_schema.md`](docs/studio_catalog_schema.md) | Link to `api.py` instead of old session module paths |

### 6. Optional guardrail (recommended)

Add a small check in [`harness/sensors/catalog_fitness.py`](harness/sensors/catalog_fitness.py) (or [`architecture_fitness.py`](harness/sensors/architecture_fitness.py)):

- **FAIL** if any `app/**/*.py` outside `studio_catalog/` contains `services.publish_reuse`, `services.cinema_catalog`, or `services.cinema_reuse`.
- Prevents regressions back to shim imports.

### 7. Verification

- `PYTHONPATH=app pytest`
- `bash harness/verify.sh`

## What we are explicitly not doing

- No DDL / migration changes.
- No new features in publish/cinema application logic.
- No second barrel elsewhere — **one** public module (`api.py`).

## Result for you as a reader

Open **[`app/services/studio_catalog/api.py`](app/services/studio_catalog/api.py)** → see every catalog type/function the rest of the app may use. Open **`application/`** and **`backends/`** only when implementing or debugging storage — same as reading `internal/` in other codebases.