---
name: movie-universe-tdd
description: TDD for universe registry, series inheritance, and catalog sync (M2).
---

# Movie universe TDD

1. Tests live under `tests/test_universe/`.
2. Use `tmp_path` YAML fixtures; never network.
3. Catalog sync: assert `StudioCatalogPort.cinema_universes` via in-memory fake or tmp SQLite DSN + `reset_studio_catalog_cache()`.
4. Run `pytest tests/test_universe/` then `bash harness/verify.sh`.