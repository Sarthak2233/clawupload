---
name: Commit then P1
overview: Stage and commit accumulated VCE, control plane, client PWA, and governance work in a small logical commit series (excluding local/junk paths), then implement phase **P1** (Topic audit + CRUD) with TDD on `topic_store` and a new CLI `topics` command group.
todos:
  - id: commit-hygiene
    content: Review git diff; exclude script.txt, topic digest, node_modules; gitignore client/node_modules if needed
    status: completed
  - id: commit-harness
    content: "Commit 1: production_harness, VCE, control_api, cli movie, control_plane, tests, requirements"
    status: completed
  - id: commit-client
    content: "Commit 2: client/ PWA source (no node_modules)"
    status: completed
  - id: commit-docs
    content: "Commit 3: phases 1.8.1, harness sensors/docs, AGENTS, skills, README; delete skill_registry from git"
    status: completed
  - id: p1-tests
    content: "TDD: audit + CRUD + unmark tests in test_topic_store.py"
    status: completed
  - id: p1-topic-store
    content: Implement topic_store audit/CRUD/unmark helpers
    status: completed
  - id: p1-cli
    content: Add typer topics_app list|audit|add|edit|delete|unmark
    status: completed
  - id: p1-close
    content: Mark P1 done in phases.json; OPERATIONS_MANUAL snippet; verify.sh + pytest
    status: completed
isProject: false
---

# Commit current work, then P1 Topic audit

## Part A — Commit strategy (agent-chosen split)

Branch: `upgraded-control-plane` (tracks `origin/upgraded-control-plane`).

### Exclude from all commits (do not `git add`)

| Path | Reason |
|------|--------|
| [`script.txt`](script.txt) | Local/test narration content, not product code |
| [`topics/shorts_TOPICSDIGEST.txt`](topics/shorts_TOPICSDIGEST.txt) | Operator topic queue churn |
| `client/node_modules/`, `client/dist/` (if present) | Build artifacts; add `client/node_modules/` to [`.gitignore`](.gitignore) in the harness/docs commit if missing |
| Any `.cursor/plans/*` that fail `git hash-object` (permission denied in sandbox) | Skip unreadable plan files; stage plans individually only when readable |
| [`app.log`](app.log) if modified | Runtime log |

### Commit series (3 commits, dependency order)

**1. `feat(cinema): production harness, VCE, and movie director`**

- Core: [`app/services/production_harness/`](app/services/production_harness/), [`app/pipelines/movie_pipeline.py`](app/pipelines/movie_pipeline.py) (thin wrapper), [`app/services/cinema/`](app/services/cinema/) (assembler refs, visual_backend, beat_sheet_schema, orchestrator/shot_planner if part of harness path)
- Control plane services: [`app/services/control_plane/`](app/services/control_plane/)
- Config: [`app/configs/model_capabilities.yaml`](app/configs/model_capabilities.yaml), [`app/configs/prompts.yaml`](app/configs/prompts.yaml) (only if harness-related)
- API/CLI: [`app/control_api/main.py`](app/control_api/main.py), [`app/cli/main.py`](app/cli/main.py) (movie approve/resume, status VCE rows)
- Checkpoint: [`app/utils/checkpoint.py`](app/utils/checkpoint.py)
- Tests: [`tests/test_production_harness/`](tests/test_production_harness/), [`tests/test_control_api/`](tests/test_control_api/), movie pipeline tests, other harness-related service tests
- Deps: [`requirements.txt`](requirements.txt) (fastapi, uvicorn, httpx)

**2. `feat(client): Vite PWA and control-plane static serve`**

- [`client/`](client/) (source + `package.json`; **not** `node_modules`)
- Control API static mount already in commit 1 — message can reference cross-commit

**3. `docs(harness): phases 1.8.1, VCE routing, fitness sensors`**

- [`harness/state/phases.json`](harness/state/phases.json), [`AGENT_ROUTING.md`](harness/state/AGENT_ROUTING.md), [`CAPABILITY_PAIRING.md`](harness/state/CAPABILITY_PAIRING.md), [`PRODUCTION_HARNESS.md`](harness/state/PRODUCTION_HARNESS.md), [`PLAN_INDEX.md`](harness/state/PLAN_INDEX.md)
- [`harness/sensors/`](harness/sensors/) (pairing, client, episode_standards), [`harness/verify.sh`](harness/verify.sh), [`harness/sensors/architecture_fitness.py`](harness/sensors/architecture_fitness.py) (`control_api` layer)
- Docs: [`docs/PRODUCT_LENS.md`](docs/PRODUCT_LENS.md), [`docs/STUDIO_CAPABILITY_MATRIX.md`](docs/STUDIO_CAPABILITY_MATRIX.md), [`docs/OPERATIONS_MANUAL.md`](docs/OPERATIONS_MANUAL.md), [`docs/movie_engine.md`](docs/movie_engine.md), [`README.md`](README.md), [`docs/control_api_universe_ui.html`](docs/control_api_universe_ui.html)
- Rules/skills: [`.cursor/rules/02-architecture-layering.mdc`](.cursor/rules/02-architecture-layering.mdc), [`.cursor/skills/cinema-continuity/`](.cursor/skills/cinema-continuity/), [`.cursor/skills/cinema-showrunner/`](.cursor/skills/cinema-showrunner/), [`.cursor/skills/cinema-episode-craft/`](.cursor/skills/cinema-episode-craft/) if new
- [`AGENTS.md`](AGENTS.md)
- Remove [`harness/state/skill_registry.md`](harness/state/skill_registry.md) from git in this commit if still tracked (file deleted in favor of AGENT_ROUTING)

### Pre-commit checks (each commit or once before final)

```bash
bash harness/verify.sh
PYTHONPATH=app venv/bin/pytest -q
```

Use user’s commit protocol: `git status`, `git diff`, HEREDOC messages; no secrets; no `git config` changes.

---

## Part B — Next best-fit: **P1 Topic audit + CRUD core**

Authoritative spec: [`harness/state/phases.json`](harness/state/phases.json) phase **P1** (`tracks.phone_remote.active_next`). **HTTP and PWA remain out of scope** for P1; P3 will expose the same helpers via Control API.

### Current baseline ([`app/services/content/topic_store.py`](app/services/content/topic_store.py))

Already has: `parse_topics_file`, `load_topics`, `topic_hash`, `load_processed_hashes`, `next_unprocessed_topic`, `mark_topic_processed`. **Missing:** audit snapshot, file CRUD, unmark, exhausted semantics aligned with audit.

[`app/control_api/main.py`](app/control_api/main.py) `GET /v1/topics` is a naive line read (no comment stripping, empty `processed`) — **do not expand HTTP in P1**; optionally add a one-line note in P1 PR description to refactor P3 route onto shared helpers.

### Data model

```mermaid
flowchart LR
  file["topics/shorts_CHANNEL.txt"]
  csv["output/topics_processed_channel.csv"]
  audit["output/topics_audit.json optional"]
  file --> pendingTopics
  csv --> processedRows
  pendingTopics --> auditHelpers
  processedRows --> auditHelpers
```

- **Pending (audit):** lines in file whose `topic_hash` ∉ processed hashes (same rule as `next_unprocessed_topic`, but list all, not first only).
- **Processed:** rows from CSV (topic_text, processed_at, video_id, hash).
- **Exhausted:** file non-empty and every file topic hash ∈ processed (or file empty → exhausted per P1 acceptance wording: “all file topics processed”).
- **Unmark:** drop row from CSV for matching `topic_hash` so topic can run again (keep file line unchanged).

### Implementation order (TDD)

1. **Tests first** — extend [`tests/test_services/test_topic_store.py`](tests/test_services/test_topic_store.py):
   - `audit_topics(channel)` → pending/processed counts, lists, `exhausted`
   - `add_topic`, `update_topic_by_hash`, `delete_topic_by_hash`
   - `unmark_processed(channel, topic_hash)`
   - Use `tmp_path` + monkeypatch `TOPICS_DIR` / `output_dir` (existing pattern)

2. **Service layer** — [`app/services/content/topic_store.py`](app/services/content/topic_store.py):
   - `list_topics_audit(channel, *, topics_dir, output_dir) -> dict` (structured; used by CLI and later P3)
   - `add_topic(channel, text)` — append normalized line to file
   - `update_topic(channel, topic_hash, new_text)` — locate line by hash of current text, rewrite file atomically (read all lines, replace one)
   - `delete_topic(channel, topic_hash)` — remove matching line from file
   - `unmark_processed(channel, topic_hash)` — filter CSV
   - Optional: `write_audit_snapshot(...)` → `output/topics_audit.json` (gitignored under `output/`)

3. **CLI** — [`app/cli/main.py`](app/cli/main.py) (mirror `catalog_app` / `movie_app`):
   - `topics_app = typer.Typer()` → `app.add_typer(topics_app, name="topics")`
   - Commands: `list`, `audit`, `add`, `edit`, `delete`, `unmark` with `--channel` (required)
   - `edit` / `delete` / `unmark` take `--hash` or positional hash; `edit` takes `--text`
   - `./run.sh topics audit --channel GENERAL` (via `studio topics …` inside container)

4. **Phase bookkeeping** — [`harness/state/phases.json`](harness/state/phases.json):
   - P1 `status`: `partial` during work → `done` when all acceptance bullets met
   - `tracks.phone_remote.active_next`: `P2` or next partial P-track item

5. **Docs** — single paragraph in [`docs/OPERATIONS_MANUAL.md`](docs/OPERATIONS_MANUAL.md) § phone remote: `studio topics` commands (no new architecture doc).

### Out of scope (explicit)

- P3 HTTP POST/PATCH/DELETE on topics
- P5 client Topics screen CRUD UI
- Changes to [`app/pipelines/shorts_pipeline.py`](app/pipelines/shorts_pipeline.py) control flow

### Verification

- `PYTHONPATH=app pytest tests/test_services/test_topic_store.py -q`
- Full `pytest` + `bash harness/verify.sh`

---

## Suggested execution sequence for the agent

1. Run `git status` / `git diff`; apply excludes; `.gitignore` tweak for `client/node_modules` if needed.
2. Create commits 1 → 3 with messages above; verify clean status for intended files.
3. P1: red tests → green `topic_store` → CLI → phases/docs → verify gate.