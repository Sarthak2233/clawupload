---
name: Phase remediation program
overview: "Keep the scored phase remediation program, and add a product-design UI contract: the real PWA is a Tailscale studio remote (not a JSON debug console), with complementary screens, integrations, and harness sensors so later P5/P9 work is mechanical."
todos:
  - id: wave0-phase-truth
    content: Persist phase scores, correct false statuses, add CONTROL_PLANE_UI.md and microcontroller UI contract in phases/harness
    status: completed
  - id: wave1-safe-produce
    content: "Fix Control API Shorts runs: set CLAWUPLOAD_ACTIVE_CHANNEL, refuse missing OAuth, tests"
    status: completed
  - id: wave2-p3-topics-http
    content: "Wire Topic Audit HTTP to topic_store: list, audit, CRUD, unmark"
    status: completed
  - id: wave3-p2-compose-auth
    content: Compose control_api, require bearer, Tailscale runbook, P2V ops notes
    status: completed
  - id: wave4-omni-p7
    content: Implement secrets_store, channel discovery merge, studio channels CLI, /v1/channels
    status: completed
  - id: wave5-p4-http
    content: Long produce, catalog/scheduler/config HTTP, movie async registry and resume
    status: completed
  - id: wave6-p5-pwa
    content: "Build real studio-remote PWA: IA, readiness, channel switcher, operator screens; browser verify"
    status: completed
  - id: wave7-cinema-picture
    content: Cinema clips, aspect, real refs, studio_media imports, subtitle invariant
    status: completed
  - id: wave8-harness-runtime
    content: Arm Board/Picture gates; director calls repair and master QC; surface QC in Cinema UI
    status: completed
  - id: wave9-docs
    content: Align README, system design, .env.example, PRODUCT_LENS UI section, OPERATIONS_MANUAL with shipped code
    status: completed
isProject: false
---

# Phase completion scores, product UI, and remediation

## Scoring method

Scores are **observed completion vs each phase’s written acceptance**, not the `status` field. A criterion counts only if the runtime path actually does it. Partial credit is used when a route or module exists but is wrong, stubbed, or disconnected.

- **100**: acceptance met in code
- **Partial**: some deliverables exist; remaining work is real
- **Inflated**: `phases.json` says `done` or overstates `acceptance_met`

Live OpenRouter/YouTube/XTTS/Tailscale runs were not executed in the audit; scores are from code inspection.

## Phase scores (numerical)

### Phone-remote track

- **P0 Roadmap artifact** — claimed `done` — **100%**. [`harness/state/phases.json`](harness/state/phases.json) is the backlog.
- **P1 Topic audit CLI** — claimed `done` — **100%**. `studio topics` + `topic_store` audit/CRUD.
- **P2 Control API skeleton** — claimed `partial` — **55%**. Health/status exist; bearer is optional when token empty; API binds `0.0.0.0`; no Compose service; MagicDNS runbook missing; `client/dist` not built.
- **P2V Remote laptop XTTS** — claimed `pending` — **70%**. Status already reports `xtts_online` and `effective_voice_provider`; gTTS fallback exists. Remaining: Tailscale URL ops notes and confirming Docker uses StudioState URL. Status should be `partial`, not `pending`.
- **P3 Topic Audit HTTP** — claimed `partial` — **15%**. `GET /v1/topics` exists but is not Topic Audit: cwd-relative path, no comment/`images=` parse, `processed` always `[]`. No audit/CRUD/unmark routes.
- **P4 Produce/scheduler/config/secrets API** — claimed `partial` — **25%**. Async Shorts `POST /v1/runs` + `GET /v1/runs/{id}` exist, but do not set `CLAWUPLOAD_ACTIVE_CHANNEL`, registry is in-memory, no Long produce, no scheduler/config/secrets HTTP, movie runs are sync.
- **P5 Unified PWA** — claimed `partial` — **35%**. Scaffold exists. Screens dump JSON, use free-text channel fields, and omit Voice/Config/Secrets. Settings is desktop-only (`NAV.slice(0, 5)` in [`client/src/components/AppShell.tsx`](client/src/components/AppShell.tsx)). Phone cannot complete Topic Audit + Shorts.
- **P6 VPS harden** — claimed `pending` — **10%**. Gitignore for `operator_secrets.json` exists; three-node runbook and Compose control plane do not.
- **P7 Multi-channel discovery** — claimed `done` — **40%**. `.env` suffix discovery and long-form channel targeting exist. Missing: `secrets_store.py`, Omni merge, `studio channels list|activate`, `/v1/channels`. **Re-open as `partial`.**
- **P8 Topic-file Shorts CLI** — claimed `done` — **100%**.
- **P9 Phone multi-channel + selective scheduling** — claimed `pending` — **5%**. Depends on P5/P8; no channel switcher UI or per-channel scheduler HTTP.

**Phone-remote unweighted average: ~50%.** North-star loop (phone → Topic Audit → produce → correct channel upload) is closer to **~25%**.

### Cinema track

- **M0 Studio catalog** — claimed `done` — **100%**.
- **M1 Cinema governance** — claimed `done` — **100%**.
- **M2 Universe registry** — claimed `done` — **95%**. Registry/voice resolver shipped; example `reference_images` are empty.
- **M3 Cinema pipeline** — claimed `partial` — **70%**. Planning + local `final.mp4` + LLM beats + CLI resume + OpenRouter stills exist. True remaining: clips, aspect, real ref conditioning, full ingest, YouTube upload, episode ledger, dialogue TTS.
- **M3.5 Episode standards** — claimed `partial` — **90%**.
- **M4 Control API cinema bootstrap** — claimed `partial` — **65%**. FastAPI/uvicorn **are** in requirements (remaining text stale).
- **M5 Visual adapter polish** — claimed `partial` — **50%**. Missing `movie_pipeline_flow.svg` and SRT/thumbnail polish.
- **M6 Production harness** — claimed `partial` — **60%**. Repair, master QC, and NL revision are **not called** from director. Board/Picture gates incomplete.
- **M7 Visual Continuity Engine** — claimed `partial` — **70%**. Remaining: ComfyUI clips, vision continuity; Picture approval is not actually armed in `full`.

**Cinema unweighted average: ~78%.** Watchable uploaded episode product is closer to **~40%**.

### Studio overall

- **Publish CLI studio (Shorts/Long upload):** ~90%.
- **Phone-remote north star:** ~25%.
- **Cinema episode product:** ~40%.
- **Control-plane UI as a product:** ~20%. Scaffold and tokens exist; operator jobs are still debug forms.
- **Docs vs code honesty:** ~35%.

```mermaid
flowchart LR
  subgraph shipped [Shipped]
    CLI[Publish CLI]
    P1[P1 topics CLI]
    Mplan[Cinema planning]
  end
  subgraph partial [Partial]
    API[Control API bootstrap]
    PWA[PWA debug screens]
    Stills[Cinema stills MP4]
  end
  subgraph missing [Missing]
    Omni[Omni secrets]
    TopicHTTP[Topic Audit HTTP]
    StudioUI[Studio remote UI]
    Clips[Cinema clips and upload]
  end
  CLI --> API
  P1 --> TopicHTTP
  API --> StudioUI
  Mplan --> Stills
  Stills --> Clips
```

## What the real frontend is

The product is a **private studio OS** operated from a phone or desktop on Tailscale. The UI is a **studio remote**, not a second video editor and not a JSON console.

Locked stack stays: Vite + React + TypeScript PWA in [`client/`](client/), desktop + mobile browser, Control API over Tailscale. Design system stays the existing dark token set in [`client/src/styles/tokens.css`](client/src/styles/tokens.css), 4px grid, 8-state controls, spring easing. No raw hex in new UI.

**Operator jobs the UI must complete without CLI:**

1. Connect to the VPS MagicDNS URL with a bearer token.
2. See whether the next run can succeed (channel OAuth, OpenRouter, voice plane, Redis, pause, pairing).
3. Audit and edit a channel topic queue.
4. Start Shorts or Long, watch stage/progress, see success or failure.
5. Run cinema from a brief, approve Story/Board/Picture, resume, inspect artifacts.
6. Switch channel and manage Omni profiles without seeing raw secrets.
7. Change safe StudioState knobs (voice URL, music, long scene counts, scheduler).

**Current UI fails that contract:** [`StatusScreen.tsx`](client/src/screens/StatusScreen.tsx), [`ProduceScreen.tsx`](client/src/screens/ProduceScreen.tsx), and [`CinemaScreen.tsx`](client/src/screens/CinemaScreen.tsx) render `JSON.stringify` dumps. Channel is a free-text input. There is no global active channel, no run dock, no blocked-reason panel, no screenplay/shot review.

### Information architecture

Phone bottom nav cannot fit 12 microcontrollers. Use **five primary destinations + More**:

- **Home** — readiness + active runs (`studio_status`, `run_progress`, `voice` summary)
- **Topics** — Topic Audit (`topic_audit`)
- **Produce** — Shorts/Long start (`produce`, `catalog`)
- **Cinema** — brief, runs, approvals (`movie_produce`, `universe_registry`, `cinema_approvals`, `continuity_capabilities`)
- **More** — Voice, Config, Secrets, Scheduler, Connection (`voice`, `config`, `secrets`, `scheduler`, `connection`)

Desktop keeps a grouped sidebar: Studio / Publish / Cinema / System. Settings/Connection must be reachable on phone.

```mermaid
flowchart TB
  subgraph phone [Phone primary]
    Home[Home readiness]
    Topics[Topic Audit]
    Produce[Produce]
    Cinema[Cinema]
    More[More]
  end
  More --> Voice[Voice]
  More --> Config[Config]
  More --> Secrets[Secrets and channels]
  More --> Scheduler[Scheduler]
  More --> Connection[Connection]
  Home --> RunDock[Active run dock]
  Cinema --> Approvals[Story Board Picture]
```

### Screen contracts (product, not stubs)

- **Connection:** MagicDNS base URL, bearer, reachability, last error. Persist locally only.
- **Home:** metric cards for Redis, XTTS vs gTTS, pause, scheduler, output counts, checkpoint stage. Pairing warnings. Active channel chip. No raw JSON as the primary view.
- **Topics:** channel from global switcher; pending vs processed; exhausted; add/edit/delete/unmark; confirm delete; never invent RSS topics.
- **Produce:** Shorts (`from-file` or topic override) and Long (niche, `num_scenes`/`num_images`, music). Disable start when readiness fails; show why. After start, poll run id automatically.
- **Runs:** job id, pipeline, stage, success/failure. Shared dock on Home and Produce.
- **Cinema:** universe list, brief intake, run list, screenplay/shot summary, approve/reject Story/CanonRefs/Board/Picture, resume render, blocked_reason, artifact paths. Not a form that requires typing run ids from memory.
- **Infra/continuity:** pairing table and warnings from `GET /v1/studio/capabilities` (keep, but drop JSON dump as the main view).
- **Voice:** XTTS URL, online/offline, effective provider, speaker; next-run voice outcome.
- **Config:** allowlisted StudioState fields only.
- **Secrets:** list profiles/channels with redacted presence; append profile; set active; soft-retire; never display raw keys.
- **Scheduler:** enable/disable farmer; next jobs; later P9 per-channel rules.

### Complementary UI the product needs

These are not extra apps. They are the glue that makes the remote usable:

- **Global channel switcher** in the shell, backed by `/v1/channels` after P7.
- **Readiness strip** on Home and Produce: OpenRouter key present, channel OAuth present, voice fallback, ComfyUI if `full`, uploads paused.
- **Blocked-reason panels** for missing secrets, exhausted topics, pairing blocks, approval gates.
- **Empty / loading / failure / disabled** states on every primary action (8-state machine).
- **Confirmations** for delete topic, pause uploads, retire secret profile.
- **Catalog chips** for channels, niches, playlists from list APIs.
- **Cinema human loop:** NL revision note field can wait until M6 revise API; approval + resume cannot.

### Integrations the UI must surface

The frontend does not call vendors directly. It surfaces studio integrations through Control API:

- Tailscale Control API + bearer
- OpenRouter configured (scripts, stills, clips)
- YouTube OAuth per active channel
- Laptop XTTS over Tailscale, else gTTS
- Redis / farmer scheduler
- Studio catalog stats (publish vs cinema)
- Universe YAML registry
- ComfyUI health when continuity is `full`
- Omni `operator_secrets.json` after Wave 4
- Cinema run folders, approvals, production manifest checkpoints

## Harness so later UI work is easy

Today [`harness/sensors/client_fitness.py`](harness/sensors/client_fitness.py) only checks scaffold files and a subset of screens. Agents can ship JSON dumps and still pass. Add a **UI contract** next to microcontroller truth:

- New [`harness/state/CONTROL_PLANE_UI.md`](harness/state/CONTROL_PLANE_UI.md): IA, screen contracts, complementary widgets, integration badges, phone vs desktop nav. Link from [`docs/PRODUCT_LENS.md`](docs/PRODUCT_LENS.md), [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md), [`harness/state/AGENT_ROUTING.md`](harness/state/AGENT_ROUTING.md).
- Extend `phases.json` `microcontrollers[]` with `ui_route`, `primary_apis`, and `pwa_acceptance` so P5 is implementable without rediscovering product intent.
- Extend `product_invariants.control_plane_ui` with `phone_primary_nav`, `requires_global_channel`, `forbids_json_as_primary_view`.
- Strengthen `client_fitness` (still no new OpenRouter sensor): required screens for Topics/Produce already exist; add checks that Settings is in mobile nav, required screen files for Voice/Config/Secrets exist once P5 wave starts, and primary screens do not use `JSON.stringify` as the only result view.
- Optional later: a `ui_contract_fitness` that maps each microcontroller id to a route. Do this in Wave 0/6, not as a surprise gate before APIs exist.

This is the “include in features and product harness” piece: UI work becomes a checklist against microcontroller contracts instead of ad-hoc screens.

## Remediation principles

- One phase at a time; mark `done` only when `acceptance_remaining` is empty.
- Phone-remote `active_next` stays **P2** until Compose/auth/status skeleton is real.
- Do not rewrite Shorts/Long pipeline control flow. Allowed: `topic_store`, `control_api`, `client/`, cinema carve-out, `studio_media`.
- TDD first for HTTP/store. UI: browser-verify desktop and phone-width after P5 changes.
- Docs follow code. Stop claiming Omni, phone Topic CRUD, or cinema clips until those paths work.
- After each coding wave: `bash harness/verify.sh`.
- UI implementation waits until the APIs it needs exist, but the **UI contract and harness** land in Wave 0 so later waves do not invent IA.

## Wave 0 — Phase truth + UI contract (no product features yet)

Update [`harness/state/phases.json`](harness/state/phases.json):

- Re-open **P7** to `partial`; set **P2V** to `partial`.
- Rewrite stale **M3/M4** remaining text.
- Record `completion_pct` per phase.
- Add UI fields on microcontrollers and `control_plane_ui` invariants.

Add [`harness/state/CONTROL_PLANE_UI.md`](harness/state/CONTROL_PLANE_UI.md) and point PRODUCT_LENS / ARCHITECTURE / AGENT_ROUTING at it. Tighten `client_fitness` only for invariants that are already true or immediately required (mobile Settings reachability can be a P5 acceptance item if changing nav now is premature). Prefer documenting the contract in Wave 0 and enforcing new screens in Wave 6.

## Wave 1 — Make existing phone produce safe (P4 slice)

Bug: [`app/control_api/main.py`](app/control_api/main.py) `POST /v1/runs` never sets `CLAWUPLOAD_ACTIVE_CHANNEL`.

- Set active channel from `body.channel`.
- Refuse produce when that channel has no OAuth token.
- Persist run registry if a small JSON store is enough.
- Tests: channel env set; missing token → 4xx.

## Wave 2 — Finish P3 Topic Audit HTTP

Replace ad-hoc `GET /v1/topics` with [`app/services/content/topic_store.py`](app/services/content/topic_store.py): list, audit, CRUD, unmark, bearer, hash/channel checks.

## Wave 3 — Finish P2 + P2V/P6 ops skeleton

- Compose `control_api`; Tailscale-only bind docs.
- Require bearer by default for non-health routes.
- Serve built `client/dist`.
- MagicDNS runbook; `.env.example` `CONTROL_API_*`.
- P2V Tailscale XTTS notes and fallback tests.

## Wave 4 — Implement Omni and re-close P7

- [`app/services/storage/secrets_store.py`](app/services/storage/secrets_store.py) append-only profiles.
- Channel discovery merge; `studio channels list|activate`; `/v1/channels`.
- Omni preferred over `.env`; produce blocked when mandatory keys missing.
- P4 `/v1/secrets/*` in this wave or immediately after.

## Wave 5 — Finish P4 HTTP surface

- Long produce; catalog lists; scheduler; `GET/PATCH /v1/config`.
- Movie async registry + HTTP resume.
- `/v1/voice` if Home/Voice screens need a dedicated payload.

These APIs are the integration surface the PWA will bind to.

## Wave 6 — Real P5 studio remote (product UI)

Implement the IA and screen contracts above against landed APIs:

- Replace JSON dumps with operator views.
- Global channel switcher, readiness strip, run dock, blocked reasons.
- Topics CRUD, Produce Shorts+Long, Cinema list/start/approve/resume.
- More: Voice, Config, Secrets, Scheduler, Connection.
- Phone nav: Home, Topics, Produce, Cinema, More. Settings reachable.
- Enforce updated `client_fitness` / UI contract.
- Browser-verify desktop and phone-width: connect → audit topic → start Shorts → see run; cinema approve path.

## Wave 7 — Cinema picture path (M3 true remaining)

- Assembler uses `generate_clip` for video shots; aspect; real refs; `studio_media` imports.
- Align `movie_9x16` burn_subtitles with invariants.
- Upload + episode ledger + dialogue as the following M3 slice.
- Cinema UI then shows clip vs still status from run artifacts.

## Wave 8 — Wire harness modules director already claims (M6/M7)

- Arm Board/Picture; `render_allowed` checks Board.
- Director calls repair and `run_master_qc`.
- Cinema UI surfaces QC/repair status from `qc_report.json` and production manifest checkpoints.

## Wave 9 — Honest docs

README, system design, `.env.example`, movie_engine, OPERATIONS_MANUAL, SVG/viewer. PRODUCT_LENS control-plane section points at the real IA, not “approval stub”.

## Implementation order

1. Wave 0 scores + UI contract/harness
2. Wave 1 wrong-channel produce
3. Wave 2 P3
4. Wave 3 P2
5. Wave 4 P7 Omni
6. Wave 5 P4 remainder
7. Wave 6 real PWA
8. Wave 7–8 cinema + harness runtime
9. Wave 9 docs
10. P6/P9 after P5 (P9 channel switcher UI uses the global switcher from Wave 6)

## Out of scope unless later amended

- Rewriting Shorts/Long generators or scene_builder contracts
- Native iOS / Electron / public domain / App Store
- In-browser video editing or timeline NLE
- Vision continuity reviewer
- Encrypting Omni secrets at rest (v1 gitignored plaintext allowed)
- Phone editing of `playlists.yaml` / `prompts.yaml`