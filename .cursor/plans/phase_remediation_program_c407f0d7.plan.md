---
name: Phase remediation program
overview: "Score every ClawUpload phase against observed code, correct false phase truth (especially P7), then remediate product gaps in dependency order: safe phone produce, Topic Audit HTTP, Compose/API hardening, Omni secrets, PWA, cinema picture/QC, then honest docs."
todos:
  - id: wave0-phase-truth
    content: Persist numerical phase scores and correct false statuses (P7 partial, P2V partial, stale M3/M4 remaining)
    status: pending
  - id: wave1-safe-produce
    content: "Fix Control API Shorts runs: set CLAWUPLOAD_ACTIVE_CHANNEL, refuse missing OAuth, tests"
    status: pending
  - id: wave2-p3-topics-http
    content: "Wire Topic Audit HTTP to topic_store: list, audit, CRUD, unmark"
    status: pending
  - id: wave3-p2-compose-auth
    content: Compose control_api, require bearer, Tailscale runbook, P2V ops notes
    status: pending
  - id: wave4-omni-p7
    content: Implement secrets_store, channel discovery merge, studio channels CLI, /v1/channels
    status: pending
  - id: wave5-p4-http
    content: Long produce, catalog/scheduler/config HTTP, movie async registry and resume
    status: pending
  - id: wave6-p5-pwa
    content: PWA screens for landed APIs; Settings on mobile nav; browser verify
    status: pending
  - id: wave7-cinema-picture
    content: Cinema clips, aspect, real refs, studio_media imports, subtitle invariant
    status: pending
  - id: wave8-harness-runtime
    content: Arm Board/Picture gates; director calls repair and master QC
    status: pending
  - id: wave9-docs
    content: Align README, system design, .env.example, movie_engine, OPERATIONS_MANUAL with shipped code
    status: pending
isProject: false
---

# Phase completion scores and product remediation

## Scoring method

Scores are **observed completion vs each phase’s written acceptance**, not the `status` field. A criterion counts only if the runtime path actually does it. Partial credit is used when a route or module exists but is wrong, stubbed, or disconnected.

- **100**: acceptance met in code
- **Partial**: some deliverables exist; remaining work is real
- **Inflated**: `phases.json` says `done` or overstates `acceptance_met`

Live OpenRouter/YouTube/XTTS/Tailscale runs were not executed in the audit; scores are from code inspection.

## Phase scores (numerical)

### Phone-remote track

- **P0 Roadmap artifact** — claimed `done` — **100%**. `harness/state/phases.json` is the backlog.
- **P1 Topic audit CLI** — claimed `done` — **100%**. `studio topics` + `topic_store` audit/CRUD.
- **P2 Control API skeleton** — claimed `partial` — **55%**. Health/status exist; bearer is optional when token empty; API binds `0.0.0.0`; no Compose service; MagicDNS runbook missing; `client/dist` not built.
- **P2V Remote laptop XTTS** — claimed `pending` — **70%**. Status already reports `xtts_online` and `effective_voice_provider`; gTTS fallback exists. Remaining: Tailscale URL ops notes and confirming Docker uses StudioState URL, not only `http://xtts-service:8020`. Status should be `partial`, not `pending`.
- **P3 Topic Audit HTTP** — claimed `partial` — **15%**. `GET /v1/topics` exists but is not Topic Audit: cwd-relative path, no comment/`images=` parse, `processed` always `[]`. No audit/CRUD/unmark routes.
- **P4 Produce/scheduler/config/secrets API** — claimed `partial` — **25%**. Async Shorts `POST /v1/runs` + `GET /v1/runs/{id}` exist, but do not set `CLAWUPLOAD_ACTIVE_CHANNEL`, registry is in-memory, no Long produce, no scheduler/config/secrets HTTP, movie runs are sync.
- **P5 Unified PWA** — claimed `partial` — **35%**. Scaffold + Connection/Status/Infra/Cinema stub exist. Topics/Produce are stubs. No Voice/Config/Secrets. Settings is desktop-only (`NAV.slice(0, 5)`). Phone cannot complete Topic Audit + Shorts.
- **P6 VPS harden** — claimed `pending` — **10%**. Gitignore for `operator_secrets.json` exists; three-node runbook and Compose control plane do not.
- **P7 Multi-channel discovery** — claimed `done` — **40%**. `.env` suffix discovery and long-form channel targeting exist. Missing: `secrets_store.py`, Omni merge, `studio channels list|activate`, `/v1/channels`. **Re-open as `partial`.**
- **P8 Topic-file Shorts CLI** — claimed `done` — **100%**.
- **P9 Phone multi-channel + selective scheduling** — claimed `pending` — **5%**. Depends on P5/P8; no channel switcher UI or per-channel scheduler HTTP.

**Phone-remote unweighted average: ~50%.** North-star loop (phone → Topic Audit → produce → correct channel upload) is closer to **~25%**, because P3–P5/P7 are the actual remote product.

### Cinema track

- **M0 Studio catalog** — claimed `done` — **100%**.
- **M1 Cinema governance** — claimed `done` — **100%**.
- **M2 Universe registry** — claimed `done` — **95%**. Registry/voice resolver shipped; example `reference_images` are empty (quality, not M2 gate).
- **M3 Cinema pipeline** — claimed `partial` — **70%**. Planning + local `final.mp4` + LLM beats + CLI resume + OpenRouter stills exist. `acceptance_remaining` is stale (stills/resume listed as missing). True remaining: clips, aspect, real ref conditioning, full ingest, YouTube upload, episode ledger, dialogue TTS.
- **M3.5 Episode standards** — claimed `partial` — **90%**. Docs/invariants exist; optional default `--duration` remains.
- **M4 Control API cinema bootstrap** — claimed `partial` — **65%**. Movie POST/approve, catalog stats, capabilities, universes list exist. FastAPI/uvicorn **are** in requirements (remaining text stale). Compose, universe HTTP CRUD, full microcontroller surface remain (overlap P2–P5).
- **M5 Visual adapter polish** — claimed `partial` — **50%**. OPERATIONS_MANUAL §15 exists. Missing `movie_pipeline_flow.svg` and SRT/thumbnail polish.
- **M6 Production harness** — claimed `partial` — **60%**. Director, brief, approvals, produce, resume, QC/repair **modules** exist. Repair, master QC, and NL revision are **not called** from director. Board/Picture gates incomplete. Vision reviewer and async revise API remain.
- **M7 Visual Continuity Engine** — claimed `partial` — **70%**. Profile, resolver, pairing, capabilities API, refs passed as paths, ComfyUI stills client exist. Remaining: ComfyUI clips, vision continuity; Picture approval is not actually armed in `full`.

**Cinema unweighted average: ~78%.** Watchable uploaded episode product is closer to **~40%**, because M3 picture/upload/dialogue and M6 runtime QC are the cinema north star.

### Studio overall

- **Publish CLI studio (Shorts/Long upload):** ~90% of the original CLI product.
- **Phone-remote north star:** ~25%.
- **Cinema episode product:** ~40%.
- **Docs vs code honesty:** ~35% (README, system design, `.env.example`, Omni claims).

```mermaid
flowchart LR
  subgraph shipped [Shipped]
    CLI[Publish CLI]
    P1[P1 topics CLI]
    Mplan[Cinema planning]
  end
  subgraph partial [Partial]
    API[Control API bootstrap]
    PWA[PWA stubs]
    Stills[Cinema stills MP4]
  end
  subgraph missing [Missing]
    Omni[Omni secrets]
    TopicHTTP[Topic Audit HTTP]
    Clips[Cinema clips and upload]
  end
  CLI --> API
  P1 --> TopicHTTP
  Mplan --> Stills
  Stills --> Clips
```

## Remediation principles

- One phase at a time; mark `done` only when `acceptance_remaining` is empty.
- Phone-remote `active_next` stays **P2** until Compose/auth/status skeleton is real; P3/P4 safety bugs can land as P4/P3 slices because they already have partial routes.
- Do not rewrite Shorts/Long pipeline control flow (`AGENTS.md` zero-touch). Allowed: `topic_store`, `control_api`, `client/`, cinema carve-out, `studio_media`.
- TDD first for new HTTP/store behavior. Mock OpenRouter/YouTube/XTTS only.
- Docs follow code. Stop claiming Omni, phone Topic CRUD, or cinema clips until those paths work.
- After each coding wave: `bash harness/verify.sh`.

## Wave 0 — Correct phase truth (no product features)

Update [`harness/state/phases.json`](harness/state/phases.json):

- Re-open **P7** to `partial`; move missing Omni/channels items into `acceptance_remaining`.
- Set **P2V** to `partial` with remaining Tailscale ops notes.
- Rewrite **M3** `acceptance_remaining` to clips/aspect/refs/upload/dialogue; drop stale “OpenRouter stills” and “CLI resume”.
- Drop **M4** “fastapi and uvicorn in requirements”.
- Record a `completion_pct` (or equivalent) per phase so agents stop treating `status: done` as 100%.
- Point `documentation_sources` at [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

This wave is the evaluation artifact the user asked for, persisted as phase truth.

## Wave 1 — Make existing phone produce safe (P4 slice, high risk)

Bug: [`app/control_api/main.py`](app/control_api/main.py) `POST /v1/runs` never sets `CLAWUPLOAD_ACTIVE_CHANNEL`; upload uses process env.

- Set active channel from `body.channel` for the run (same contract as CLI/Celery).
- Refuse produce when that channel has no OAuth token.
- Persist run registry beyond process memory if a small JSON store is enough; otherwise document restart loss and persist in Wave 3.
- Tests: channel env is set; missing token → 4xx; wrong-channel upload cannot happen.

## Wave 2 — Finish P3 Topic Audit HTTP

Replace the ad-hoc reader in `GET /v1/topics` with [`app/services/content/topic_store.py`](app/services/content/topic_store.py):

- `GET /v1/topics?channel=` pending + processed + counts
- `GET /v1/topics/audit?channel=`
- `POST/PATCH/DELETE` + unmark, bearer required, hash/channel checks
- Tests against tmp topic files, no network

Then P5 Topics screen can stop being a stub.

## Wave 3 — Finish P2 + start P2V/P6 ops skeleton

- Add `control_api` Compose service; document Tailscale-only bind (no public publish).
- Require bearer by default for non-health routes (empty token must not disable auth in production).
- Serve built `client/dist`.
- OPERATIONS_MANUAL MagicDNS runbook; `.env.example` gets `CONTROL_API_*`.
- P2V: document laptop XTTS MagicDNS URL; confirm status + fallback tests.

## Wave 4 — Implement Omni and re-close P7 (user chose re-open)

P7 acceptance is currently false. Implement:

- [`app/services/storage/secrets_store.py`](app/services/storage/secrets_store.py): append-only profiles in `output/operator_secrets.json`; never return raw secrets; never in-place mutate secret fields.
- Channel discovery merging Omni + `.env` suffix keys.
- CLI `studio channels list|activate`.
- `GET /v1/channels` (and active selection).
- Runtime: active Omni profile preferred over `.env`; produce blocked on VPS when mandatory keys missing.
- TDD for discovery, activation, redacted GET, reject in-place mutation.

P4 secrets HTTP (`/v1/secrets/*`) can land in the same wave or immediately after, since P4 lists those routes.

## Wave 5 — Finish P4 HTTP surface

- Long produce on `/v1/runs` (pipeline, niche, scenes/images).
- Catalog list: channels, niches, playlists.
- Scheduler enable/status.
- `GET/PATCH /v1/config` for `config_allowlist`.
- Movie async run registry + HTTP resume after approve.
- Voice fields already on `/v1/status`; add `/v1/voice` only if P5 needs it.

## Wave 6 — Finish P5 PWA against landed APIs

- Topics CRUD, Produce Shorts+Long, run progress, Voice, Config, Secrets, channel switcher later in P9.
- Put Settings on mobile nav.
- Cinema: list/start/resume, not only approve.
- Verify in browser on desktop and a phone-width viewport.

## Wave 7 — Cinema picture path (M3 true remaining)

Keep Shorts/Long untouched. Cinema carve-out allows assembler/`studio_media` work.

- Drive [`movie_assembler.py`](app/services/cinema/movie_assembler.py) through `generate_clip` for video shots.
- Pass aspect into still generation.
- Use real reference conditioning, not path text in the prompt.
- Import `studio_media` directly; drop cinema shims on the runtime path.
- Align `movie_9x16` `burn_subtitles` with `product_invariants.movie_video`.
- Upload + episode ledger + dialogue TTS as the following M3 slice (large; do not mix into clip wiring).

## Wave 8 — Wire harness modules the director already claims (M6/M7)

- Arm Board/Picture pending states; `render_allowed` checks Board.
- Call bounded repair and `run_master_qc` from director after assemble.
- ComfyUI clip workflow remains M7 remaining unless operator JSON is in scope.
- Vision reviewer stays later.

## Wave 9 — Honest docs (after the code waves they describe)

Update only to match shipped behavior:

- [`README.md`](README.md): CLI studio + partial control plane; remove Omni-without-`.env` until Wave 4 ships.
- [`ClawUpload_System_Design.md`](ClawUpload_System_Design.md): cinema, Control API, Tailscale; retire or archive the `copy`.
- [`.env.example`](.env.example): Control API, continuity, ComfyUI, catalog, model ids.
- [`docs/movie_engine.md`](docs/movie_engine.md), OPERATIONS_MANUAL Omni/Tailscale/Shorts duration, SVG/`architecture_viewer`.
- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) stays the vertical map.

## Suggested implementation order vs phase IDs

1. Wave 0 phase scores (truth)
2. Wave 1 wrong-channel produce
3. Wave 2 P3
4. Wave 3 P2
5. Wave 4 P7 Omni
6. Wave 5 P4 remainder
7. Wave 6 P5
8. Wave 7–8 cinema
9. Wave 9 docs
10. P6/P9 after P5

P2V can ride with Wave 3 because most runtime already exists.

## Out of scope unless later amended

- Rewriting Shorts/Long generators or scene_builder contracts
- Public domain / App Store
- Vision continuity reviewer
- Encrypting Omni secrets at rest (phases allow gitignored plaintext in v1)