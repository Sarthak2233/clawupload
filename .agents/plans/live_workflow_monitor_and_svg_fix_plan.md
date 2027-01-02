# Implementation Plan (v2 — Hardened): Live Pipeline & LangGraph Monitor + Docs SVG Fix

## Goal Description

Build a **real, live Pipeline & LangGraph Execution Monitor** inside the ClawUpload React PWA (`client/`, route `/workflows`) — not just a static docs page — so that for any **Channel ID** (defaulting to the active header channel, with an "All channels" option) and **Run ID**, you can immediately see:

- Which pipeline track is running (**Shorts**, **Long-Form**, **CinemaCrewGraph**, or **CinemaReviewLoop**).
- Which exact **LangGraph agent / node** (or deterministic Shorts/Long stage) is currently invoked, finished, waiting at a human `interrupt()` gate, skipped, blocked by cost cap, or failed.
- What **checkpoint state** is saved in `output/cinema_graph.db` (`thread_id=run_id` and `thread_id={run_id}:review`), including `next` nodes, approvals, casting pauses, plot mandates, dirty shots, and `events.jsonl` model I/O per node.
- **Channel isolation & live updates**: automatic polling while a run is active, stopping automatically once completed/failed/paused.
- **Docs SVG rendering fix**: fix why some `docs/*.html` viewers fail to show SVG images outside `file://` Chrome, and optionally surface the 12 Archify SVGs safely inside the authenticated PWA as a **Diagrams** tab.

---

## Verified Root-Cause Audit (Before Planning)

### 1. Why the frontend cannot show live LangGraph / agent state today
- `app/services/observability/run_trace.py` emits 7 event types (`run_start`, `route_decision`, `model_io`, `frame_chain`, `lipsync`, `spend_gate`, `run_end`), **but no `graph_node` (`enter` / `exit` / `interrupt` / `error`) events** and no `stage_change` events in `run_worker.py`.
- `_summarize_events()` does not count `runpod_calls` yet (only `cache`, `colab_hub`, `openrouter`, `gtts`, `musetalk`).
- `output/cinema_graph.db` (`SqliteSaver`) holds the real LangGraph checkpoints for `CinemaCrewGraph` and `CinemaReviewLoop`, **but no Control API endpoint reads it**.
- `GET /v1/runs` returns all channels mixed together without merging active `MovieRuns` + `RunTrace` summaries or filtering by `channel`.
- `client/src/components/TraceDrawer.tsx` is a flat chronological event log — there is no visual node graph or live stage rail inside the React app.

### 2. Why some `docs/*.html` fail to render SVGs
- All 12 SVGs in `assets/svg_files/` **are valid XML**, contain `xmlns="http://www.w3.org/2000/svg"`, `width`, `height`, and `viewBox`, and smoke-rendered cleanly in headless Google Chrome via `file://` (`52 KB`–`164 KB` PNGs each).
- **Root causes found:**
  1. **Unmounted HTTP paths:** `app/control_api/main.py` only serves `/app` and `/app/assets` — it does **not** serve `/docs` or `/assets/svg_files/*.svg`. Opening `docs/architecture_viewer.html` on `http://localhost:8080/...` returns `404`.
  2. **Relative parent-path blocking in previews:** `docs/architecture_viewer.html` uses `<img src="../assets/svg_files/...">`. IDE HTML previewers or local servers rooted at `docs/` block or 404 `../assets/`.
  3. **Unescaped HTML text bug:** In `docs/architecture_viewer.html`, `"output/channels/<CH>/"` renders as `"output/channels//"` because `<CH>` is parsed as an HTML tag.
  4. **Legacy overwrite hazard:** `POST /v1/diagrams/sync` in `app/control_api/main.py` still invokes legacy `scripts/sync_diagrams.py`, which overwrites the new Archify SVGs with outdated cyan/slate diagrams if triggered.

---

## Frontend Design Plan (`frontend-design` + `modern-web-guidance`)

### Pass 1: Compact Token & Layout Concept
Grounded in ClawUpload's existing brand system (`client/src/styles/tokens.css`, espresso charcoal / parchment ink / vermilion signal — **zero raw hex outside `tokens.css`**, **zero `transition: all`**, **zero external CDN/fonts**):

- **Color roles:** `--bg-canvas` (`#141210`) canvas, `--bg-base` (`#1b1917`) side rail & stage backdrop, `--bg-surface` (`#23201d`) node rows & inspector panel, `--ink-primary` (`#ede3cf`) labels, `--brand-vermilion-solid` (`#c83a23`) active action / live pulse, `--status-ok` (`#62be93`) completed, `--status-warn` (`#e5aa47`) human `interrupt()` gate, `--status-info` (`#7ab3d9`) actively running node, `--status-err` (`#f06a6a`) blocked/failed.
- **Typography:** `--font-display` (`Space Grotesk`) for screen title and node titles, `--font-sans` (`IBM Plex Sans`) for descriptions and copy, `--font-mono` (`IBM Plex Mono`, `tabular-nums`) for `run_id`, `thread_id`, latency, and USD amounts.
- **Layout:** Responsive master-detail studio console — top filter/channel bar, compact run strip on left (or horizontal scroll on phone), central **Stage & Agent State Rail** (the single memorable visual element), and right-hand **Node Inspector + Events** drawer (collapsing below the rail on viewports `< 1024px`).

```text
+-------------------------------------------------------------------------+
| Workflows            [Channel: TOPICSDIGEST v] [All]   [Live • 2s] [Ref]|
| Tabs: [ Active & Recent ]  [ LangGraph Map ]  [ Diagrams (12) ]         |
+-------------------------------------------------------------------------+
| Runs (scoped)  | CinemaCrewGraph · run_9f3a12 · thread=run_9f3a12       |
| -------------- | ------------------------------------------------------ |
| > movie  9f3a  |  [1] screenwriter      completed   1.4s   $0.002       |
|   TOPICSDIGEST |   |                                                    |
|   waiting gate |  [2] cast_reconcile    completed   0.3s   $0.000       |
|                |   |  (branch: confirm_all -> END awaiting_casting)     |
|   shorts c18b  |  [3] director_dp       completed   0.2s   $0.000       |
|   TOPICSDIGEST |   |                                                    |
|   running      |  [4] script_supervisor completed   0.1s   $0.000       |
|                |   |                                                    |
|   long   44e2  |  [5] cost_gate         completed   0.1s   RunPod $0.55 |
|   TOPICSDIGEST |   |  (branch: over_cap -> END blocked_budget_cap)      |
|   completed    |  [6] human_story_gate  WAITING     Gate A [Approve][X] |
+----------------+--------------------------------------------------------+
                 | Inspector: human_story_approval                        |
                 | Checkpoint values · Warnings · Matched model_io events |
                 +--------------------------------------------------------+
```

### Pass 2: Review & Revisions Against the Brief
- **Avoided SaaS card soup:** Instead of chopping every node into identical shadowed boxes with ALL-CAPS eyebrows and middle-dot metadata strings, nodes sit on a **single connected vertical rail** with crisp left-edge status bars and inline branch labels — visually encoding execution order and real conditional exits.
- **Avoided decorative noise:** Motion is reserved solely for the currently running node indicator (disabled under `prefers-reduced-motion`). No gratuitous fade-in animations on load.
- **Modern Web Guidance alignment:**
  - Single-row scrollable `role="tablist"` with `aria-selected` underline indicator drawn via border pseudo-element (never color alone, WCAG 1.4.1).
  - `role="tabpanel"` paired with `hidden` and `tabindex="0"` when empty.
  - `aria-live="polite"` region announcing node/gate transitions when live polling updates state.
  - Semantic `<button>` / `<nav>` / `<aside>` landmarks, visible `:focus-visible`, `44px` coarse-pointer tap targets on mobile.
- **Plain, operator-first copy:** "Waiting for Story approval" instead of `interrupt_pending`; "Runs on CPU ($0/hr)" instead of jargon; exact fix hints on empty/error states.

---

## Resilience & Restraint Review (v2 Hardening Findings)

Re-auditing the live codebase (`output/`, `crew_graph.py`, `review_loop.py`, `run_registry.py`, `run_trace.py`, `MovieRunsTab.tsx`) caught **8 concrete failure modes** that v1 would have hit in production:

| # | Finding (Verified in Code) | Hardening Built Into v2 Plan |
|---|---|---|
| **1** | **`output/cinema_graph.db` and `output/traces/` do not exist on clean hosts.** Calling `SqliteSaver.from_conn_string()` on a `GET` request would silently *create* an empty DB and run schema DDL. | Check `db_path.is_file()` first. Open SQLite strictly in **read-only URI mode** (`file:{path}?mode=ro`, `uri=True`, `timeout=0.5`, never `SqliteSaver` DDL on GET). Return `checkpoint_source: "missing" \| "sqlite_ro" \| "locked_fallback"` without mutating disk. |
| **2** | **`MovieProductionState` has no `channel` field.** Filtering `/workflows` by active header channel would either hide Cinema runs or leak them across channels. | Resolve `channel` with deterministic precedence: `events.jsonl` `run_start.channel` → `output/movies/<U>/<run_id>/manifest.json` → `control_runs.json` → `null` (tagged `unscoped`, shown under **All channels** or an explicit "Include unscoped movies" toggle — never silently mis-attributed). |
| **3** | **Gate A dual-source mismatch.** `CinemaCrewGraph` pauses on LangGraph `interrupt({"gate": "Story"})` (`thread_id=run_id`), while `MovieRunsTab` currently calls `POST /v1/movie/runs/{u}/{id}/approve`, which only writes file-based `approvals.json`. | Tag each waiting gate with `gate_source: "langgraph_interrupt" \| "file_approvals" \| "repair_interrupt"`. Only show the matching action button and wire `POST /v1/movie/runs/{u}/{id}/approve` (or dedicated resume flag) to resume the correct backing store instead of leaving `cinema_graph.db` stuck forever. |
| **4** | **Non-atomic `control_runs.json` & orphaned `"running"` rows.** `run_registry.py` writes with `path.write_text(...)`, and a killed server leaves runs stuck `"running"` forever. | Use atomic temp-file + `os.replace()` in `run_registry.py`. Detect stale active runs (dead PID / no heartbeat / no trace event for >10 min) and display **`stalled`** instead of spinning forever. |
| **5** | **SQLite lock contention & trace disk failures.** Concurrent writes or root-owned `output/` (`PermissionError`, as seen with `compute_hub/`) must never crash either pipelines or status APIs. | Catch `sqlite3.OperationalError` / `PermissionError` in `graph_inspector.py` and fall back gracefully to `events.jsonl` + disk `manifest.json`/`approvals.json`/`edit_notes_v*.json`. Wrap `emit_graph_node()` so tracing failures stay silent no-ops. |
| **6** | **Polling storms & browser memory leaks.** Naive `setInterval(2000)` stacks overlapping requests over slow Tailscale/phone links, keeps hitting `401`/`404`, and leaks SVG `Blob` URLs. | Use **chained `setTimeout` + `AbortController`** (next tick waits for prior response), **exponential backoff** (`2s → 4s → 8s → 30s`, stop immediately on `401`/`404`), pause when `document.visibilityState === "hidden"` or run state is terminal (`completed \| failed \| stalled \| awaiting_* \| blocked_*`), keep last-good UI data on transient errors with a stale banner, and call `URL.revokeObjectURL()` on every SVG `Blob` URL on swap/unmount. |
| **7** | **Oversized payloads & SVG/path security.** Unbounded checkpoint dicts (`beat_sheet`, `shot_list`, base64) bloat phone polling; inline SVG injection risks CSS/script leakage. | Project **redacted, bounded summaries only** (truncating previews, capping checkpoint history at 20 steps, never returning raw base64 or secrets). Strictly validate `run_id` / `universe_id` / `filename` (`^[a-z0-9_]+\.svg$` + `resolve()` inside `assets/svg_files/`). Serve SVGs with `X-Content-Type-Options: nosniff` + `Cache-Control: private, max-age=300` and render strictly via `<img src={blobUrl}>` — **never** `dangerouslySetInnerHTML`. |
| **8** | **Restraint / zero unintended mutation.** Monitoring should be strictly read-only until a human clicks an explicit action. | Never touch `shorts_pipeline.py` or `long_video_pipeline.py` internals; never auto-resume gates on load; return **`409 Conflict`** on `POST /v1/diagrams/sync` (explaining Archify JSONs are authoritative) rather than overwriting or silently faking success. |

---

## User Review Required

> [!IMPORTANT]
> **Frontend location:** This adds a first-class **`/workflows`** screen inside `client/` (desktop rail under **Operate**, mobile reachable from **More**, plus `⌘K` search and direct links from **Dashboard** and **Cinema → Runs & Approvals**). Phone bottom nav stays cleanly at 5 items (`Home · Content · Create · Cinema · More`) to preserve `client_fitness.py` and mobile ergonomics.

> [!WARNING]
> **Legacy `POST /v1/diagrams/sync` guard:** Clicking **Sync Diagrams** in Health currently runs `scripts/sync_diagrams.py`, which overwrites the new Archify SVGs with legacy cyan/slate diagrams. This plan proposes making `POST /v1/diagrams/sync` verify/list the Archify SVG pairs instead of overwriting them (or refusing with a clear message unless `--legacy` is explicitly passed). Confirm you want that protection enabled.

## Open Questions

> [!NOTE]
> 1. **Channel filter default:** Should `/workflows` default to the **active header channel** with a quick `"All channels"` toggle (recommended), so switching the topbar channel immediately scopes the visible runs and LangGraph threads?
> 2. **Diagrams inside the PWA:** Should the 12 Archify SVGs be included as a **Diagrams** tab inside `/workflows` (served securely via authenticated `GET /v1/diagrams/{slug}.svg` so they always render on desktop and phone over Tailscale), in addition to fixing `docs/architecture_viewer.html`?

---

## Proposed Changes

### 1. Backend Observability & LangGraph Checkpoint Inspector

#### [MODIFY] [run_trace.py](file:///home/sarakb/projects/clawupload/app/services/observability/run_trace.py)
- Add `emit_graph_node(graph, node, status, phase=None, detail=None, thread_id=None)` emitting event type `"graph_node"` (`status`: `enter | exit | interrupt | skip | error`) — non-breaking additive event type, scrubbed through `redact_value()`.
- Update `_summarize_events()` to also count `runpod_calls` (when `chosen_backend == "runpod"` or `provider == "runpod"`) and `graph_nodes_seen`.
- Add optional `channel: str | None = None` filter to `list_run_traces(limit=50, channel=None)`.

#### [MODIFY] [crew_graph.py](file:///home/sarakb/projects/clawupload/app/services/production_harness/crew_graph.py)
- Wrap each of the 6 nodes (`screenwriter`, `cast_reconcile`, `director_dp`, `script_supervisor`, `cost_gate`, `human_story_approval`) with a tiny helper that calls `emit_graph_node("CinemaCrewGraph", node, "enter"|"exit"|"interrupt"|"error", ...)`.
- No behavior or checkpoint schema changes; tracing stays best-effort no-op outside a bound run trace.

#### [MODIFY] [review_loop.py](file:///home/sarakb/projects/clawupload/app/services/production_harness/review_loop.py)
- Wrap each of the 7 nodes (`critic`, `mark_passed`, `mark_max_passes`, `apply_cpu_patches`, `gpu_cost_gate`, `human_repair_approval`, `rerender_dirty_shots`) with `emit_graph_node("CinemaReviewLoop", ...)`.

#### [MODIFY] [run_worker.py](file:///home/sarakb/projects/clawupload/app/control_api/run_worker.py)
- Emit initial stage update and pass a small `on_stage` / `emit_graph_node("shorts"|"long", ...)` marker around start/completion/failure so Shorts and Long runs show live status cleanly without touching `shorts_pipeline.py` or `long_video_pipeline.py` control flow (respecting the zero-touch core rule!).

#### [MODIFY] [run_registry.py](file:///home/sarakb/projects/clawupload/app/services/control_plane/run_registry.py)
- Switch `_persist()` from direct `write_text()` to atomic temp-file + `os.replace()` in the same directory so concurrent polls never read a truncated `control_runs.json`.
- Catch `PermissionError` gracefully on read/write (matching `LocalMailbox` behavior) so read-only environments never throw `500`.

#### [NEW] [graph_inspector.py](file:///home/sarakb/projects/clawupload/app/services/control_plane/graph_inspector.py)
- **Strictly read-only** helper inspecting `output/cinema_graph.db` using `sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=0.5)` **only when `db_path.is_file()`** (never creates DB, never runs `SqliteSaver` DDL on GET) for both threads:
  - `thread_id = run_id` (`CinemaCrewGraph`)
  - `thread_id = f"{run_id}:review"` (`CinemaReviewLoop`)
- Gracefully degrades on `sqlite3.OperationalError` / `PermissionError` / missing DB to `events.jsonl` + disk artifacts (`manifest.json`, `approvals.json`, `edit_notes_v*.json`).
- Resolves `channel` deterministically (`run_start.channel` → `manifest.json` → `control_runs.json` → `null` labeled `unscoped`).
- Detects `stalled` active runs (no `run_end` and no trace/checkpoint mtime update for configurable threshold, default 10 min, when no live worker PID is active).
- Returns bounded, `redact_value()`-scrubbed JSON:
  - `channel`, `universe_id`, `pipeline`, `run_id`, `status` (`queued | running | waiting_gate | stalled | completed | blocked | failed`), `phase`, `active_node`, `waiting_gate` (`Story` | `Casting` | `Repair` | `null`), `gate_source` (`langgraph_interrupt` | `file_approvals` | `repair_interrupt` | `null`), `checkpoint_source` (`sqlite_ro` | `trace_fallback` | `disk_fallback` | `missing`), `next_nodes[]`, `nodes[]`, `checkpoints[]` (capped at 20 steps), `interrupt_payload` (truncated/redacted), and `summary` (incl. `runpod_calls`).
- Synthesizes deterministic track rails for `shorts` and `long` from `RunRecord` + `events.jsonl` so every vertical shares one clean payload contract.

#### [MODIFY] [main.py](file:///home/sarakb/projects/clawupload/app/control_api/main.py)
- `GET /v1/workflows/runs?channel=<CH>&include_unscoped=false&pipeline=<shorts|long|movie>&limit=50` — merges `run_registry` runs, `output/movies/*` disk runs, and `output/traces/*` traces, filtered strictly by resolved `channel` (with `include_unscoped=true` option for older Cinema runs without channel metadata).
- `GET /v1/workflows/{run_id}/graph?universe_id=<U>` — validates `run_id`/`universe_id` via strict ID regex (rejects traversal with `400`), returns the bounded read-only `graph_inspector` payload.
- `GET /v1/diagrams/{filename}` — safely serves `assets/svg_files/<filename>` (strict regex `^[a-z0-9_]+\.svg$`, `resolve().is_relative_to(svg_dir)`, `media_type="image/svg+xml"`, `X-Content-Type-Options: nosniff`, `Cache-Control: private, max-age=300`, bearer-gated).
- Protect `POST /v1/diagrams/sync`: return `409 Conflict` stating Archify JSONs in `assets/archify/candidates/` are authoritative so legacy `scripts/sync_diagrams.py` cannot silently overwrite SVGs.

---

### 2. Frontend API & Live Workflows Feature (`client/`)

#### [MODIFY] [client.ts](file:///home/sarakb/projects/clawupload/client/src/api/client.ts)
- Add types `WorkflowRunItem`, `WorkflowNodeState`, `WorkflowGraphPayload`, `GraphNodeStatus`.
- Add `api.listWorkflowRuns({ channel?, pipeline?, limit? })`, `api.getWorkflowGraph(runId, universeId?)`, and `api.fetchDiagramSvg(filename)` (fetches with `Authorization: Bearer` header and converts to a revocable `Blob` object URL so bearer tokens are never put in URL query strings).

#### [NEW] [WorkflowsScreen.tsx](file:///home/sarakb/projects/clawupload/client/src/screens/WorkflowsScreen.tsx)
- Route: `/workflows` (URL-synced `?tab=runs|map|diagrams&run=<id>&scope=channel|all`).
- Header with active channel scope toggle (`Active channel` vs `All channels`), Live Poll toggle (`2s`, auto-pauses when run finishes or tab hidden via `document.visibilityState`), and Refresh.
- **Tab 1 — Active & Recent Runs:** Filter pills (`All`, `Movie`, `Shorts`, `Long`, `Waiting gate`), channel badge, active node/stage, spend, gate badge, quick click to open live rail.
- **Tab 2 — Execution & LangGraph Map:** Renders `WorkflowGraphRail` (switches automatically between `CinemaCrewGraph`, `CinemaReviewLoop`, `Shorts`, or `Long`, with sub-toggle for Crew vs Review when both threads exist) + `NodeInspectorPanel` + explicit **Approve / Reject** buttons wired cleanly to `gate_source` (`langgraph_interrupt` vs `file_approvals` vs `repair_interrupt`).
- **Tab 3 — Architecture Diagrams (12):** In-app viewer for all 12 Archify SVGs loaded via `api.fetchDiagramSvg()` (rendered strictly via `<img src={blobUrl}>`, revoking prior `Blob` URLs on change/unmount), with zoom controls and diagram selector.
- **Polling resilience:** Chained `setTimeout` + `AbortController`, exponential backoff on transient failures (`2s → 4s → 8s → 30s`), immediate stop on `401`/`404` or terminal states (`completed | failed | stalled | awaiting_* | blocked_*`), pause when `document.visibilityState === "hidden"`, and stale-data banner retaining last-known-good state instead of blanking the screen.

#### [NEW] [WorkflowGraphRail.tsx](file:///home/sarakb/projects/clawupload/client/src/components/workflows/WorkflowGraphRail.tsx)
- Renders the connected vertical **Stage & Agent State Rail** for any of the 4 tracks (`crew`, `review`, `shorts`, `long`), showing step index, node/agent name, live status bar, backend tag (`RunPod`, `Colab`, `OpenRouter`, `CPU FFmpeg`), duration, cost, and conditional branch label (e.g. `paused_for_casting → END`, `over_cap → END`, `loop → critic`).

#### [NEW] [NodeInspectorPanel.tsx](file:///home/sarakb/projects/clawupload/client/src/components/workflows/NodeInspectorPanel.tsx)
- Shows selected node's Python module/function, artifact output, conditional edge rule, LangGraph checkpoint state snippet (human-readable key/value rows — **never** raw `JSON.stringify` as the primary view), matched `events.jsonl` entries (prompt SHA, preview disclosure, latency, USD), and inline Gate approval controls when the node is `waiting_gate`.

#### [NEW] [WorkflowsScreen.css](file:///home/sarakb/projects/clawupload/client/src/components/workflows/WorkflowsScreen.css)
- Uses **only** `var(--*)` tokens from `client/src/styles/tokens.css`, explicit transitions (no `transition: all`), `@media (prefers-reduced-motion: reduce)`, single-row scrollable tablist with `aria-selected` underline border, and responsive mobile stacking (`< 1024px`).

#### [MODIFY] [App.tsx](file:///home/sarakb/projects/clawupload/client/src/App.tsx)
- Register `<Route path="workflows" element={<WorkflowsScreen />} />`.

#### [MODIFY] [AppShell.tsx](file:///home/sarakb/projects/clawupload/client/src/components/AppShell.tsx)
- Add `{ to: "/workflows", label: "Workflows", icon: GitBranch }` inside the `Operate` group on the desktop rail. Leave `PHONE_NAV` at 5 items (`Home · Content · Create · Cinema · More`).

#### [MODIFY] [MoreScreen.tsx](file:///home/sarakb/projects/clawupload/client/src/screens/MoreScreen.tsx) & [CommandSearchModal.tsx](file:///home/sarakb/projects/clawupload/client/src/components/CommandSearchModal.tsx)
- Add **Workflows & LangGraph** link/search entry (`keywords: "langgraph agent state trace pipeline graph diagrams"`).

#### [MODIFY] [StatusScreen.tsx](file:///home/sarakb/projects/clawupload/client/src/screens/StatusScreen.tsx) & [MovieRunsTab.tsx](file:///home/sarakb/projects/clawupload/client/src/components/cinema/MovieRunsTab.tsx)
- Add one-click `"Open in Workflows"` button next to `"Inspect Trace"` / `"Trace"` deep-linking straight to `/workflows?tab=map&run=<run_id>`.

---

### 3. Fix `docs/*.html` SVG Rendering

#### [MODIFY] [architecture_viewer.html](file:///home/sarakb/projects/clawupload/docs/architecture_viewer.html)
- Fix unescaped HTML text (`output/channels/&lt;CH&gt;/`).
- Add an `onerror` fallback on `#diag-img` showing clear actionable copy if the viewer is opened from a sandboxed preview or URL that blocks `../assets/svg_files/` (directing the user to either open `/app/workflows?tab=diagrams` in the running Studio PWA or open `docs/architecture_viewer.html` directly from disk in Chrome).
- Also add an explicit check notice in [README.md](file:///home/sarakb/projects/clawupload/README.md) pointing to both `/app/workflows?tab=diagrams` (authenticated live PWA) and `docs/architecture_viewer.html` (`file://`).

#### [MODIFY] [CONTROL_PLANE_UI.md](file:///home/sarakb/projects/clawupload/harness/state/CONTROL_PLANE_UI.md)
- Document the `/workflows` screen contract and updated Operate navigation item so UI governance stays truthful.

---

## Verification Plan

### Automated Tests (TDD First)
1. **Unit tests (new):**
   - `tests/test_observability/test_graph_node_events.py` — verifies `emit_graph_node()` writes redacted `graph_node` events and `_summarize_events()` counts `runpod_calls`.
   - `tests/test_control_plane/test_graph_inspector.py` — verifies:
     - missing `cinema_graph.db` returns `checkpoint_source="missing"` and **does NOT create the file**;
     - real `CinemaCrewGraph` (Gate A interrupt + cast pause + budget cap) and `CinemaReviewLoop` (CPU patch + Repair interrupt) inspected strictly read-only (`mode=ro`);
     - SQLite lock / corrupt file gracefully degrades to `events.jsonl` + disk artifacts without throwing;
     - channel attribution precedence (`run_start.channel` → `manifest.json` → `control_runs.json` → `null`);
     - `stalled` detection for orphaned `"running"` rows;
     - secret/base64 redaction and checkpoint payload truncation.
   - `tests/test_control_api/test_workflows_api.py` — tests `GET /v1/workflows/runs?channel=...` (incl. `include_unscoped`), `GET /v1/workflows/{run_id}/graph` traversal rejection (`400`), `GET /v1/diagrams/{slug}.svg` (`200 image/svg+xml`, `nosniff`, rejects `../` and non-`.svg` with `400/404`), and `POST /v1/diagrams/sync` returning `409 Conflict` without modifying `assets/svg_files/`.
2. **Full repo verification gate:**
   ```bash
   npm --prefix client run build
   bash harness/verify.sh
   ```
   Confirms Ruff, MyPy, TypeScript, Vite bundle, all **9** fitness sensors (`token_fitness.py`, `client_fitness.py`, `architecture_fitness.py`, etc.), full PyTest suite, and Layer 3 CLI smoke.

### Manual & Visual Verification
1. Open the running Studio PWA at `http://127.0.0.1:8080/app/workflows` (desktop `1440×900` and mobile `390×844`):
   - Switch active channel in the topbar → verify runs list scopes immediately; toggle **All channels** → verify cross-channel visibility.
   - Select a Cinema run with a checkpoint in `output/cinema_graph.db` → inspect **Crew Graph** and **Review Loop** rails, click a node to verify inspector details and trace events, confirm Gate approval controls appear only when waiting.
   - Open the **Diagrams (12)** tab → confirm every Archify SVG renders crisply over HTTP with zero broken images and zoom works.
   - Open `docs/architecture_viewer.html` in Chrome → verify `output/channels/<CH>/` text renders properly and SVGs display (or fallback notice triggers if blocked by an IDE preview).
