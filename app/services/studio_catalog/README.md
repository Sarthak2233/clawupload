# Studio catalog

Single package for the **clawupload_studio.db** catalog: domain models, pluggable backends, and application services (publish reuse + cinema sessions).

## Read first

1. [docs/studio_catalog_schema.md](../../../docs/studio_catalog_schema.md) — tables and when rows appear.
2. `get_studio_catalog()` in [catalog.py](catalog.py) — entry point.

## Layout

```
studio_catalog/
  catalog.py              # get_studio_catalog(), DSN factory
  ports.py                # StudioCatalogPort + repository protocols
  domain/models.py        # dataclasses (no SQL)
  application/            # business logic (no SQL)
    blobs.py              # archive paths, sha verify
    publish/              # shorts/long session + reuse
    cinema/               # movie session + flashback
  backends/
    from_dsn.py           # sqlite:// and memory://
    sqlite/               # SQL adapter + repos/
    memory/               # in-memory fake for tests
  migrations/             # versioned DDL
```

## DSN

| DSN | Backend |
|-----|---------|
| `sqlite:///output/clawupload_studio.db` (default) | SQLite file |
| `memory://` | In-memory fake (tests) |

Set `CLAWUPLOAD_CATALOG_DSN`. Opt-out of writes: `CLAWUPLOAD_NO_CATALOG=1`. Skip reuse: `CLAWUPLOAD_FORCE_REGEN=1`.

## Who calls the catalog

Import **only** from [`api.py`](api.py):

| Caller | Typical imports |
|--------|-----------------|
| shorts/long pipeline | `publish_catalog_session` |
| image/video generators | `PublishReuseService`, `get_publish_catalog_context`, `get_studio_catalog` |
| movie pipeline | `cinema_catalog_session`, `get_studio_catalog` |
| universe registry | `get_studio_catalog` |

Implementation modules under `application/` and `backends/` are internal to this package.

## Adding a new DB backend

1. Implement all protocols in [ports.py](ports.py) under `backends/<name>/`.
2. Register scheme in [backends/from_dsn.py](backends/from_dsn.py).
3. Keep migrations in `migrations/` or backend-specific migration runner.

Pipelines must only use `StudioCatalogPort`, never import `sqlite3`.