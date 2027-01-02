# Control plane UI contract

The PWA in `client/` is a **ClawUpload Studio** control plane for phone and desktop on Tailscale — grounded in the arcade-claw logo (`assets/.html`: `#1B1917` espresso charcoal, `#EDE3CF` parchment cream, `#D9432B` vermilion) with creator-studio ergonomics. It is not a JSON debug console and not a video editor.

Phase truth: [`phases.json`](phases.json) `product_invariants.control_plane_ui` and `microcontrollers[]` (`ui_route`, `primary_apis`, `pwa_acceptance`).

## Operator jobs (no CLI required)

1. Unlock with the bearer password. On the same origin as the Control API, the URL is already known.
2. Follow the in-app **Guide** (`/guide`) or **Dashboard** onboarding stepper for step-by-step setup and copyable `./run.sh` commands.
3. Finish Setup: keys, active channel, voice, music (scoped to the header channel).
4. See Health & Farmer: Redis, OpenRouter, YouTube OAuth, XTTS or gTTS, ComfyUI, Colab Compute Hub failover card, pause, continuity, maintenance, and per-channel Shorts Farmer timer/window/keep-alive + global kill-switch + all-channel schedule summary.
5. Audit, search, bulk-import, inline-edit, and delete a channel Shorts queue, plus manage the **Long-form topic queue & AI Topic Curator** (`P10`).
6. Start Shorts or Long with a 2-column Create wizard, visual media-mix bar, live `Channel → Playlist` preview, prompt/script override, scene/image counts, music picker, and watch run stage + Trace.
7. Cinema Studio (4 tabs): **Cast & Models** (large portrait approval cards, canon packs, voice seeds, locations), **Casting & Story Room** (turn-based REST chat bubbles, proposal lock cards, plot mandates, ledger), **Launch Episode** (cast/outfit picker, 90s pilot card, live `$` spend cap meter), and **Runs & Approvals** (stage-gate stepper, screenplay/shot_list, lip-sync & timbre warnings, Trace Drawer).
8. Switch channel and manage isolated folder credentials (`output/channels/<CHANNEL>/` including optional `env.json`) without seeing raw secrets.
9. Search and change allowlisted StudioState knobs (per-channel overrides + global) with Save/Revert bar, Reset defaults dialog, and edit `playlists.yaml` profiles.

## Navigation IA

- **Desktop top bar (56px):** sidebar collapse toggle, `ClawMark` + `ClawUpload`, Quick Search (`⌘K` / `/`), `?` Guide shortcut, active channel avatar pill + switcher, vermilion `+ Create` menu.
- **Desktop rail (240px / 64px collapsed):** Workspace (`Dashboard`, `Content`, `Create`), Cinema (`Cinema Studio`), Operate (`Workflows`, `Health & Farmer`, `Setup`, `Guide`), Configure (`Settings`, `Secrets`, `Connection`).
- **Phone bottom nav:** **Home · Content · Create · Cinema · More** (with Setup, Health & Farmer, Guide, Settings, Secrets, Connection reachable from More and top bar).

## Screen contracts

| Screen | Route | Must show | Must not |
|--------|-------|-----------|----------|
| Connection | `/settings` | Bearer password (surfaces exact server `401` detail; probes fast `/v1/channels`); remote URL only when the page is not served by this API | Commit secrets; mask missing server token as wrong password |
| Workflows | `/workflows` | Channel-scoped live runs, read-only LangGraph `CinemaCrewGraph` / `CinemaReviewLoop` rail & inspector, gate approvals wired to `gate_source`, and authenticated Diagrams (12 SVGs) tab | Auto-create `cinema_graph.db` on GET; `dangerouslySetInnerHTML` for SVGs; raw `JSON.stringify` primary view |
| Guide | `/guide` | Full brand stamp header, live setup/compute status dots, searchable workflow chapters with copyable `./run.sh` commands & deep links | Hardcode fake ready states; expose secrets |
| Setup | `/more/setup` | Read-only channel-scoped checklist (`api.setup(active)`) with human labels + direct action links | Dotted StudioState keys; duplicate channel dropdown or credential panels |
| Health & Farmer | `/more/health` | Per-channel Farmer timer panel, Colab Compute Hub card (`GET /v1/compute-hub/status`), Redis, OAuth, voice, continuity, cleanup & diagram sync | JSON dump as primary view; auto-enabling timers; tunnel controls |
| Dashboard | `/` | Collapsible onboarding stepper, 3 Quick-Create format cards, readiness/compute strip, recent runs + Trace Drawer | `JSON.stringify` as the only view |
| Content & Queues | `/topics` | URL-synced `?tab=shorts\|long\|curator`: Shorts Queue CRUD, `P10` Long Queue (`GET/POST /v1/topics/long`), AI Topic Curator (`POST /v1/topics/long/curate`) | Invent RSS topics; `window.prompt`/`window.confirm` |
| Create | `/produce` | 2-col wizard, `Shorts`/`Long` format cards, live `Channel → Playlist` preview, media mix bar, blockers checklist, auto-poll run dock + Trace | Free-text-only channel with no catalog; fake dry-run claim |
| Cinema Studio | `/cinema` | 4 URL-synced tabs (`?tab=cast\|room\|launch\|runs`), portrait approval cards, REST chat bubbles, plot mandates, cost estimator, stage-gate approvals, Trace | Require typing run ids from memory; inline style soup; WS bearer token in URL |
| Settings | `/more/config` | Searchable category tabs, channel-scoped allowlisted knobs, sticky Save/Revert bar, Reset defaults `<dialog>`, `PlaylistEditorPanel` | Secrets; raw dotted keys as labels |
| Secrets | `/more/secrets` | Single place for channel creation + per-channel folder credentials (`output/channels/<CHANNEL>/`: OAuth client, YouTube connect, OpenRouter key, optional `env.json`) | Raw keys |

Legacy routes `/infra`, `/more/voice`, and `/more/scheduler` redirect to Health & Farmer. `/more/connection` renders Connection.

## Design

Tokens live exclusively in `client/src/styles/tokens.css`, enforced by `harness/sensors/token_fitness.py` (which scans both `docs/` and `client/src/` CSS and forbids `transition: all`). Strict 4px grid, matte tonal elevation, 8-state controls, self-hosted fonts (`Space Grotesk`, `IBM Plex Sans`, `IBM Plex Mono`), zero external CDNs, `44px` coarse-pointer tap targets, `safe-area-inset-bottom`, `prefers-reduced-motion`, and `color-scheme: dark`.
