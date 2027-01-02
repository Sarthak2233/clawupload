# Remediation Plan: Integration Hardening, Latest Plan Verification & Documentation Drift

## Goal Description

Verify and finish the latest active plan ([new_channel_setup_148d00c9.plan.md](file:///home/sarakb/projects/clawupload/.cursor/plans/new_channel_setup_148d00c9.plan.md), todo `verify-both-setups` still `in_progress`), fix real runtime/integration bugs discovered during the audit (including **5 modules caching `OPENROUTER_API_KEY` at import time**, a **hanging pytest test**, **16 MyPy errors**, **1 Ruff error**, and missing Docker mounts on `control_api`), and remediate documentation drift across every Markdown file in the repository.

---

## Current Health Snapshot (Observed)

| Check | Status | Details |
|---|---|---|
| `client/` TypeScript (`tsc --noEmit`) | **PASS** | 0 errors; `client/dist/` built Dec 28 01:40 |
| All 7 fitness sensors | **PASS** | `architecture`, `token`, `catalog`, `canon_yaml`, `episode_standards`, `pairing`, `client` |
| `pytest` (with `CLAWUPLOAD_CINEMA_BEAT_STUB=1`) | **PASS** | **180 passed, 3 warnings** in 6.72s |
| `pytest` (default env, via `harness/verify.sh`) | **HANG** | `tests/test_pipelines/test_movie_pipeline.py` calls live OpenRouter when `OPENROUTER_API_KEY` is in the shell |
| `ruff check app/ --ignore E501` | **FAIL (1)** | `app/services/universe/memory.py:4` unused `import os` |
| `mypy app/` | **FAIL (16)** | 16 errors across 4 files (details in Wave 2 below) |
| `output/channels/TOPICSDIGEST/` | **OK** | Migrated `client_secrets.json` (383B) + `youtube_token.json` (1192B); root files preserved; gitignored |

---

## User Review Required

> [!CAUTION]
> **Critical Credential-Switching Bug Found:** Five modules cache `OPENROUTER_API_KEY` at **Python import time**, so switching channels via `PUT /v1/channels/active` or activating an Omni profile does **not** actually switch the OpenRouter key used for LLM scripts, titles, music selection, images, video clips, or cinema beat sheets inside a running Control API process:
> 1. [openrouter.py](file:///home/sarakb/projects/clawupload/app/utils/openrouter.py#L14) (impacts `image_generator.py` and `openrouter_video_generator.py`)
> 2. [llm_orchestrator.py](file:///home/sarakb/projects/clawupload/app/services/cinema/llm_orchestrator.py#L18) (also causes `test_movie_pipeline.py` to hit live OpenRouter)
> 3. [script_writer.py](file:///home/sarakb/projects/clawupload/app/services/content/script_writer.py#L13)
> 4. [youtube_title.py](file:///home/sarakb/projects/clawupload/app/services/content/youtube_title.py#L15)
> 5. [music_selector.py](file:///home/sarakb/projects/clawupload/app/services/media/music_selector.py#L14)

> [!WARNING]
> **Docker `control_api` Missing Runtime Mounts:** [docker-compose.yml](file:///home/sarakb/projects/clawupload/docker-compose.yml#L92-L115) mounts `./output`, `./topics`, `./universes`, and `./client/dist:ro`, but does **not** mount `./assets/music`, `./temp`, `./logs`, or `./voices:ro`. Any Shorts/Long run started via `POST /v1/runs` inside Docker cannot access music beds or XTTS voice references and loses temp/log persistence.

> [!IMPORTANT]
> **Duplicate System Design File:** `ClawUpload_System_Design copy.md` (123 lines) is **newer** than `ClawUpload_System_Design.md` (115 lines), which still omits Movie, `studio_catalog`, `control_api`, `studio_media`, `client/` PWA, and per-channel folders. This plan merges everything into `ClawUpload_System_Design.md` and deletes the duplicate copy.

---

## Open Questions

> [!IMPORTANT]
> Please confirm your preference on these 4 design decisions before execution:
>
> 1. **New-channel OpenRouter key isolation:** When a newly created channel (e.g. `KIDS`) has no `output/channels/KIDS/openrouter.key`, should it **fall back to `.env`'s `OPENROUTER_API_KEY`** (current behavior) or **strictly stay unconfigured** until its own key is saved (preventing accidental spend on `TOPICSDIGEST`'s key)?
> 2. **Omni profiles UI (`SecretsScreen.tsx`):** The latest channel-setup work replaced the Omni `operator_secrets.json` profiles UI in [SecretsScreen.tsx](file:///home/sarakb/projects/clawupload/client/src/screens/SecretsScreen.tsx) with per-channel setup panels, leaving Omni documented in `README.md`, `OPERATIONS_MANUAL.md`, `CONTROL_PLANE_UI.md`, and `phases.json`. Should we **(a)** restore a collapsible Omni profiles section in `SecretsScreen.tsx`, or **(b)** update docs to mark per-channel folders as primary and Omni as legacy/API-only?
> 3. **Duplicate operations manual (`docs/manual.md`):** Should we replace [docs/manual.md](file:///home/sarakb/projects/clawupload/docs/manual.md) with a short redirect stub pointing to [docs/OPERATIONS_MANUAL.md](file:///home/sarakb/projects/clawupload/docs/OPERATIONS_MANUAL.md) (recommended: one home per fact), or maintain both files?
> 4. **Strict `harness/verify.sh`:** Currently `ruff`, `mypy`, and `pytest` append `|| echo Warning`, so `verify.sh` exits `0` even with 16 MyPy errors or lint errors, and it skips `client/` TypeScript checking. Should we make Layer 1/2 fail the gate on real errors and add `tsc --noEmit` for `client/`?

---

## Proposed Changes

Ordered so runtime correctness and test stability land before documentation alignment.

### Wave 1 — Dynamic Credential Switching & `new_channel_setup` Integration Fixes

```mermaid
flowchart LR
  Switch["PUT /v1/channels/active"] --> Apply["apply_channel_credentials(ch)"]
  Apply --> Env["os.environ (OPENROUTER_API_KEY + YOUTUBE_ACCESS_TOKEN_JSON_<CH>)"]
  Env --> OR["utils/openrouter.py (_api_key())"]
  Env --> SW["script_writer.py (_api_key())"]
  Env --> YT["youtube_title.py (_api_key())"]
  Env --> MS["music_selector.py (_api_key())"]
  Env --> LLM["llm_orchestrator.py (_api_key())"]
```

#### [MODIFY] [openrouter.py](file:///home/sarakb/projects/clawupload/app/utils/openrouter.py), [llm_orchestrator.py](file:///home/sarakb/projects/clawupload/app/services/cinema/llm_orchestrator.py), [script_writer.py](file:///home/sarakb/projects/clawupload/app/services/content/script_writer.py), [youtube_title.py](file:///home/sarakb/projects/clawupload/app/services/content/youtube_title.py), [music_selector.py](file:///home/sarakb/projects/clawupload/app/services/media/music_selector.py)
- Replace module-level `OPENROUTER_API_KEY = os.getenv(...)` / `_OPENROUTER_API_KEY = os.getenv(...)` reads inside request functions with dynamic lookup `os.getenv("OPENROUTER_API_KEY", "").strip()` (via a tiny local helper `_get_openrouter_api_key()` so channel switches take effect immediately without restart).
- Add regression tests verifying switching `os.environ["OPENROUTER_API_KEY"]` after import updates the `Authorization: Bearer ...` header sent to mocked `requests.post`.

#### [MODIFY] [channel_credentials.py](file:///home/sarakb/projects/clawupload/app/services/storage/channel_credentials.py)
- Fix leak in `apply_channel_credentials`: when the resolved key is empty and `_base_openrouter` is empty/None, explicitly `os.environ.pop("OPENROUTER_API_KEY", None)` instead of leaving the previous channel's key in `os.environ`.
- Anchor default `store_path()` and `channels_dir()` to `_PROJECT_ROOT / "output" / ...` (matching `topics_dir()` and `token_file_path()`), while still respecting `CLAWUPLOAD_CHANNEL_CREDENTIALS_PATH` / `CLAWUPLOAD_CHANNELS_DIR`.
- If Open Question 1 chooses strict isolation for new channels, gate fallback to `_base_openrouter` behind `not folder.is_dir() or _has_current_setup_token(ch)`.

#### [MODIFY] [auth.py](file:///home/sarakb/projects/clawupload/app/services/youtube/auth.py)
- Track whether `_refresh_if_needed(creds)` actually refreshed the token (return `(creds, refreshed)` or compare `creds.token`), and call `_persist_channel_token` only when refreshed or when the channel folder lacks `youtube_token.json` — avoids rewriting files on every API call.

#### [MODIFY] [main.py](file:///home/sarakb/projects/clawupload/app/control_api/main.py)
- Validate channel id via `normalize_channel()` in `PUT /v1/channels/active` (matching `POST /v1/channels`).
- Honor `body.include_music` in `POST /v1/runs` (pass into `cfg["include_music"]` for both Shorts and Long pipelines).
- Anchor default `_movie_run_dir` / `list_movie_runs` root (and `run_registry.py` `_store_path()`, `secrets_store.py` `store_path()`) to project root so API behavior does not depend on working directory.
- Note in code/docs that `POST /v1/runs` mutates process-global `os.environ` in background threads (running two different channels concurrently in one API process is a follow-up refactor if needed).

#### [MODIFY] [docker-compose.yml](file:///home/sarakb/projects/clawupload/docker-compose.yml)
- Add missing runtime volume mounts to `control_api`:
  - `./assets/music:/app/assets/music:z`
  - `./temp:/app/temp:z`
  - `./logs:/app/logs:z`
  - `./voices:/app/voices:ro,z`
- Add `CONTROL_API_ALLOW_INSECURE=${CONTROL_API_ALLOW_INSECURE:-0}` to `control_api.environment` (matching other explicit `CONTROL_API_*` vars) and use `${OPENROUTER_API_KEY:-}` so starting Compose with an empty `.env` (BYOK mode) does not emit Compose interpolation warnings.

#### [MODIFY] [NewChannelSetupPanel.tsx](file:///home/sarakb/projects/clawupload/client/src/components/NewChannelSetupPanel.tsx) *(and optionally [SecretsScreen.tsx](file:///home/sarakb/projects/clawupload/client/src/screens/SecretsScreen.tsx) per Open Question 2)*
- Add an optional OpenRouter key input step on `NewChannelSetupPanel` (or keep clear link/guidance pointing to the selected-channel panel after auto-switch).
- Per Open Question 2, either restore a collapsible Omni profiles section in `SecretsScreen.tsx` or leave it per-channel-only and update docs.

---

### Wave 2 — Fix Static Checkers, Hanging Test & Verification Gate

#### [MODIFY] [memory.py](file:///home/sarakb/projects/clawupload/app/services/universe/memory.py)
- Remove unused `import os` (fixes the sole Ruff error).

#### [MODIFY] [connection.py](file:///home/sarakb/projects/clawupload/app/services/studio_catalog/backends/sqlite/connection.py) & [from_dsn.py](file:///home/sarakb/projects/clawupload/app/services/studio_catalog/backends/from_dsn.py)
- Narrow `raw: str = dsn or os.getenv("CLAWUPLOAD_CATALOG_DSN") or DEFAULT_DSN` to eliminate the `str | None` errors.
- Ensure `resolve_sqlite_path` returns `str` (cast/decode `parsed.path`).
- Fix `StudioCatalogPort` Protocol attribute variance (`@property` read-only attributes or matching concrete annotations on `FakeStudioCatalog` / `SqliteStudioCatalog`) so MyPy accepts both backends as `StudioCatalogPort`.

#### [MODIFY] [director.py](file:///home/sarakb/projects/clawupload/app/services/production_harness/director.py)
- Line 107: ensure `xtts_url: str = str(p.config.get("xtts_service_url") or os.getenv("XTTS_SERVICE_URL") or "http://localhost:8020")`.

#### [MODIFY] [main.py](file:///home/sarakb/projects/clawupload/app/cli/main.py)
- Narrow `characters` / `duration` / `universe` / `premise` / `target_channel` after the `if missing: raise typer.Exit(code=1)` check (using `assert ... is not None` or explicit narrowed locals), and avoid redefining `outfit_map` across the `resume` vs non-resume branches.

#### [MODIFY] [conftest.py](file:///home/sarakb/projects/clawupload/tests/conftest.py)
- Set `monkeypatch.setenv("CLAWUPLOAD_CINEMA_BEAT_STUB", "1")` in an autouse fixture (individual tests testing the LLM beat sheet path can override it explicitly with mocks). Prevents `test_movie_pipeline_review_only_writes_manifest` from making live OpenRouter calls and hanging `verify.sh`.

#### [MODIFY] [verify.sh](file:///home/sarakb/projects/clawupload/harness/verify.sh) *(subject to Open Question 4)*
- Fail the gate on non-zero exit from `ruff`, `mypy`, and `pytest` instead of masking with `|| echo Warning`.
- Add `client/` TypeScript check (`./client/node_modules/.bin/tsc --noEmit` when `client/node_modules` is present).

---

### Wave 3 — Remediate Documentation Drift (Single Source of Truth)

| File | Action | Drift Found → Remediation |
|---|---|---|
| [ClawUpload_System_Design.md](file:///home/sarakb/projects/clawupload/ClawUpload_System_Design.md) | **MODIFY** | Stale (omits Movie, `studio_catalog`, `control_api`, `studio_media`, `production_harness`/VCE, `client/` PWA, `output/channels/<CHANNEL>/`). Replace with merged, accurate system design including all current planes & 180s Shorts cap. |
| `ClawUpload_System_Design copy.md` | **DELETE** | Duplicate newer draft; remove once merged into `ClawUpload_System_Design.md` so only one system design doc exists. |
| [README.md](file:///home/sarakb/projects/clawupload/README.md) | **MODIFY** | Still frames control plane as CLI-only; omits `control_api` + `client/` PWA on Tailscale, omits `universe` / `movie` / `produce` / `catalog` from CLI table, omits `output/channels/<CHANNEL>/` setup and `studio_media` / VCE summary. Update to match shipped code. |
| [OPERATIONS_MANUAL.md](file:///home/sarakb/projects/clawupload/docs/OPERATIONS_MANUAL.md) | **MODIFY** | Lines 408 & 538 still cite `≤60s` / `> ~60s` (actual cap in `pipelines.yaml` is **180s**). Add `output/channels/<CHANNEL>/` folder layout, `POST /v1/channels` + OAuth connect/complete endpoints, and align Omni vs per-channel Secrets UI note per Open Question 2. Add missing `control_api` runtime mounts note. |
| [manual.md](file:///home/sarakb/projects/clawupload/docs/manual.md) | **MODIFY** | Outdated `v2.3` duplicate with `≤60s` cap and no Movie/PWA/Catalog/Channels/Topics. Replace with redirect pointer to `OPERATIONS_MANUAL.md` (per Open Question 3) or update fully. |
| [multi_channel_operations_guide.md](file:///home/sarakb/projects/clawupload/docs/multi_channel_operations_guide.md) | **MODIFY** | Line 120 cites `≤60s` (fix to `≤180s`). Add `output/channels/<CHANNEL>/` folder architecture, new-channel Setup UI/API flow, and Omni fallback order (`output/channels/<CH>/` → `.env` → root `youtube_token_<CH>.json` → root `client_secrets.json`). |
| [FIRST_TEST.md](file:///home/sarakb/projects/clawupload/FIRST_TEST.md) | **MODIFY** | Line 10 has broken fenced markdown (`` ```Get secrets first./venv/bin/python ...``` ``). Line 15 comment says `topics/shorts_TECH.txt` before a `--channel TOPICSDIGEST` command (fix to `topics/shorts_TOPICSDIGEST.txt`). Add pointer to the PWA `Setup` / `New channel` option. |
| [PRODUCT_LENS.md](file:///home/sarakb/projects/clawupload/docs/PRODUCT_LENS.md) | **MODIFY** | Line 67 lists `More (Voice/Config/Secrets/Scheduler/Connection)` — update to actual IA: `More (Setup/Health/Config/Secrets/Connection)` (with Voice/Scheduler/Infra redirecting to Health). |
| [STUDIO_CAPABILITY_MATRIX.md](file:///home/sarakb/projects/clawupload/docs/STUDIO_CAPABILITY_MATRIX.md) | **MODIFY** | Approvals row omits **`Board`** stage (wired in director & `ApproveRequest`). Update header note (no longer "M6 spike" only; includes M7 VCE + `studio_media` consolidation). |
| [movie_engine.md](file:///home/sarakb/projects/clawupload/docs/movie_engine.md) | **MODIFY** | Explicitly include `Board` alongside `Story` / `CanonRefs` / `Picture` approvals. |
| [architecture_viewer.html](file:///home/sarakb/projects/clawupload/docs/architecture_viewer.html) | **MODIFY** | Update doc pointer string from `M3–M5 (partial)` to `M3–M7 (partial)`. |
| [CONTROL_PLANE_UI.md](file:///home/sarakb/projects/clawupload/harness/state/CONTROL_PLANE_UI.md) | **MODIFY** | Align Secrets row (per Open Question 2) and document `New channel` setup flow (`POST /v1/channels`, `oauth-client`, `youtube/connect|complete`). Align Produce row with what `ProduceScreen.tsx` actually exposes (or note backlog fields). |
| [PLAN_INDEX.md](file:///home/sarakb/projects/clawupload/harness/state/PLAN_INDEX.md) | **MODIFY** | Currently indexes only 3 of the 14 plans in `.cursor/plans/`. Add rows for the newer Dec 27–28 plans (`new_channel_setup_148d00c9`, `phase_remediation_program_9daa06f0`, `studio_media_consolidation_9d707f04`, `vce_governance_recalibration_854ce800`, `commit_then_p1_caf10d5c`, etc.) with clear role/status labels. |
| [phases.json](file:///home/sarakb/projects/clawupload/harness/state/phases.json) | **MODIFY** | Record per-channel folder credential store (`output/channels/<CHANNEL>/`), `Setup`/`Health` routes, and update `updated` date & `acceptance_met` on P5/P7 if warranted. Clarify `tracks.phone_remote.active_next` (`P5` live Tailscale verification vs `P6` hardening). |
| [progress.md](file:///home/sarakb/projects/clawupload/harness/state/progress.md) & [session-handoff.md](file:///home/sarakb/projects/clawupload/harness/state/session-handoff.md) | **MODIFY** | Untouched since Jul 29 2026; refresh to reflect current harness sensors (`catalog`, `canon_yaml`, `episode_standards`, `pairing`, `client`), Control API, PWA, and pointer to `phases.json` as live truth. |
| [new_channel_setup_148d00c9.plan.md](file:///home/sarakb/projects/clawupload/.cursor/plans/new_channel_setup_148d00c9.plan.md) | **MODIFY** | Mark `verify-both-setups` `completed` only after Wave 1 + verification pass. |

*(Files checked and already accurate — no edit needed: [docs/ARCHITECTURE.md](file:///home/sarakb/projects/clawupload/docs/ARCHITECTURE.md), [docs/studio_catalog_schema.md](file:///home/sarakb/projects/clawupload/docs/studio_catalog_schema.md), [app/services/studio_catalog/README.md](file:///home/sarakb/projects/clawupload/app/services/studio_catalog/README.md), [harness/state/AGENT_ROUTING.md](file:///home/sarakb/projects/clawupload/harness/state/AGENT_ROUTING.md), [topics/README.md](file:///home/sarakb/projects/clawupload/topics/README.md), [AGENTS.md](file:///home/sarakb/projects/clawupload/AGENTS.md).)*

---

## Verification Plan

### Automated Tests
1. **New TDD tests (Wave 1):**
   - Dynamic `OPENROUTER_API_KEY` read tests for `utils/openrouter.py`, `script_writer.py`, `youtube_title.py`, `music_selector.py`, `llm_orchestrator.py` (confirming runtime env switch after module import).
   - `channel_credentials.py` tests: switching from channel with `openrouter.key` to channel without key when `_base_openrouter` is unset clears `OPENROUTER_API_KEY`.
   - `auth.py` test: `_persist_channel_token` skips write when credentials are already valid and channel folder token exists.
   - `control_api` test: `PUT /v1/channels/active` rejects invalid channel names (`400`) and `POST /v1/runs` forwards `include_music`.
2. **Full verification gate:**
   - `bash harness/verify.sh` — must exit `0` with **0 Ruff errors**, **0 MyPy errors**, **all 7 fitness sensors passing**, and **all pytest tests passing** (without manual `CLAWUPLOAD_CINEMA_BEAT_STUB=1` override and without hanging).
3. **Frontend build & type-check:**
   - `cd client && npm run build` (runs `tsc -b && vite build`) — must pass cleanly.

### Manual Verification (Browser — finishing `new_channel_setup_148d00c9.plan.md`)
1. Run `PYTHONPATH=app venv/bin/python -m control_api.main` (with a local test `CONTROL_API_BEARER_TOKEN`).
2. Open `http://127.0.0.1:8080/app/` on desktop and mobile-width viewports:
   - Sign in with bearer token.
   - Verify **Setup** shows `TOPICSDIGEST` resolving cleanly from existing `.env` / root / migrated folder setup without breaking.
   - Verify **New channel** panel creates a test channel (in a temp dir or cleaned up afterward), shows OAuth client upload + Connect YouTube flow, and switches cleanly in the header dropdown.
   - Verify **Secrets**, **Health**, **Config**, **Topics**, **Produce**, and **Cinema** load with zero console/API errors and zero raw secret leaks.
3. Verify `docs/` links and markdown fences render cleanly (especially `FIRST_TEST.md` and `ClawUpload_System_Design.md`).
