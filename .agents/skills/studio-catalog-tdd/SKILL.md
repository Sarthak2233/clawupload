---
name: studio-catalog-tdd
description: TDD workflow for studio catalog and publish reuse (M0).
---

# Studio catalog TDD

1. Add tests under `tests/test_services/test_studio_catalog.py`.
2. Import catalog helpers from `services.studio_catalog.api`; use `FakeStudioCatalog` for policy tests without SQL.
3. Use `tmp_path` + `SqliteStudioCatalog` for migration integration.
4. Mock OpenRouter only when testing generator hooks end-to-end.
5. Cinema vertical-local reuse: `tests/test_services/test_cinema_reuse_policy.py` + `test_cinema_catalog.py` (never assert publish index from cinema path).
6. Migration v2: assert `vertical_blob_bridge_audit` table after `migrate()`.
7. Run `pytest tests/test_services/test_studio_catalog.py tests/test_services/test_cinema_catalog.py tests/test_services/test_cinema_reuse_policy.py` then `bash harness/verify.sh`.