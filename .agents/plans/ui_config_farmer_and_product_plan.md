# Product Design, Full UI Configurability, Shorts Farmer Timer & Flaw Remediation Plan

> **Scope guardrail:** This plan integrates and hardens **what already exists in the backend/CLI** — plus the requested **Shorts Farmer timer & keep-alive window**, **minimal interactive frontend product design**, **full UI configurability**, **flaw fixes**, and **complete README runbook**. It intentionally **does not** implement unfinished roadmap phases (no movie YouTube upload, dialogue TTS, vision reviewer, ComfyUI clip workflow, or live Tailscale VPS validation).

**Risk Tier (`right-interaction`):** `moderate` → `high` on scheduler execution & per-channel credential isolation (wrong schedule or leaked credentials can spend API credits or upload to the wrong YouTube channel).

---

## 1. Observed Flaw Register (Every Flaw Found So Far)

Every entry below is **Observed** directly in repository files.

### Critical & High Severity

| # | Severity | Location | Flaw & Concrete Impact | Decision |
|---|---|---|---|---|
| F1 | **Critical** | [scheduler/main.py](file:///home/sarakb/projects/clawupload/app/scheduler/main.py#L21-L31) | When `scheduler.enabled` is `false`, `start()` returns `False`, sleeps 30s, and exits `1`. Docker `restart: unless-stopped` **crash-loops the container forever**. | Replace with a persistent idle control loop that polls `studio_state.json` every 15s, starts/stops/reloads APScheduler live, and writes a heartbeat file. |
| F2 | **Critical** | [scheduler/scheduler.py](file:///home/sarakb/projects/clawupload/app/scheduler/scheduler.py#L41-L60), [playlists.yaml](file:///home/sarakb/projects/clawupload/app/configs/playlists.yaml) | Reads `playlist.get("schedule")` from `playlists.yaml`, but **zero entries have `schedule:`**. Enabling the farmer schedules **0 jobs silently**. | Store timer/interval/keep-alive rules in `StudioState` (`scheduler.*`, editable from UI & CLI) with optional `playlists.yaml` cron fallback. |
| F3 | **Critical** | [control_api/main.py](file:///home/sarakb/projects/clawupload/app/control_api/main.py#L576-L598) | `GET /v1/scheduler` inspects an **in-memory `studio_scheduler` singleton inside the API process**, which is never started. It can never see jobs or liveness of the separate `scheduler` container. | Separate process writes `output/scheduler_heartbeat.json` (PID, running, paused/window state, jobs, next_run, last_error, `updated_at`); API reads heartbeat + `StudioState`. |
| F4 | **Critical** | [services/queue/tasks.py](file:///home/sarakb/projects/clawupload/app/services/queue/tasks.py#L50-L56) | Celery worker sets `CLAWUPLOAD_ACTIVE_CHANNEL` but **never calls `apply_channel_credentials(channel)`**. Scheduled Shorts miss `output/channels/<CH>/openrouter.key` and `youtube_token.json`. | Call `apply_channel_credentials(channel)` before constructing `ShortsPipeline` inside the Celery task. |
| F5 | **High** | [youtube/playlist_manager.py](file:///home/sarakb/projects/clawupload/app/services/youtube/playlist_manager.py#L23-L60) | `output/playlist_cache.json` is a flat global `{title: id}` dict, **not keyed by channel**. Two channels sharing a playlist title (e.g. `"Mind Bending Ideas"`) collide and fail insert. | Key cache per channel (`{CHANNEL: {title: id}}`) with read migration for legacy flat entries. |
| F6 | **High** | [core/state.py](file:///home/sarakb/projects/clawupload/app/core/state.py#L15), [app/main.py](file:///home/sarakb/projects/clawupload/app/main.py#L68), [cli/main.py](file:///home/sarakb/projects/clawupload/app/cli/main.py#L399) | **Split-brain channel config:** `active_configurations.active_channel_id` (`TOPICSDIGEST`) vs hardcoded `shorts.default_channel: "TECH"`. CLI and `app/main.py` ignore `active_channel_id`; PWA Config shows both side-by-side. | Make `active_configurations.active_channel_id` the single source of truth; remove `"TECH"` default; keep `shorts.default_channel` only as deprecated fallback and hide from UI. |
| F7 | **High** | [core/state.py](file:///home/sarakb/projects/clawupload/app/core/state.py#L46) | `DEFAULT_STATE["scheduler"]["enabled"]` is **`True`**, contradicting README, Operations Manual ("DISABLED BY DEFAULT"), and `output/studio_state.json` (`false`). Fresh deploys start farming immediately. | Change default to `False`. |
| F8 | **High** | [control_api/main.py](file:///home/sarakb/projects/clawupload/app/control_api/main.py#L493-L545), [core/constants.py](file:///home/sarakb/projects/clawupload/app/core/constants.py#L19-L26), [utils/checkpoint.py](file:///home/sarakb/projects/clawupload/app/utils/checkpoint.py#L8) | **Cross-channel clobbering on concurrent runs:** `POST /v1/runs` runs threads sharing process-global `os.environ` (`OPENROUTER_API_KEY`, `CLAWUPLOAD_ACTIVE_CHANNEL`, `YOUTUBE_ACCESS_TOKEN_JSON_<CH>`) **and** shared temp/output/checkpoint paths (`temp/run_state.json`, `temp/images`, `temp/audio`, `output/shorts/short.mp4`, `output/long/long.mp4`). | **Per-run isolated subprocess** with dedicated child `env` + **per-channel working directories** (`temp/channels/<CH>/...`, `output/channels/<CH>/shorts|long|voice_cache`). Concurrent **different** channels run safely in parallel; only a duplicate run for the **same** channel returns `409 Conflict`. |

### Medium & Low Severity

| # | Severity | Location | Flaw | Decision |
|---|---|---|---|---|
| F9 | **Medium** | [image_generator.py](file:///home/sarakb/projects/clawupload/app/services/media/image_generator.py#L18) vs [model_capabilities.yaml](file:///home/sarakb/projects/clawupload/app/configs/model_capabilities.yaml#L3) | Fallback image model is `sourceful/riverflow-v2-fast` in Python vs `google/gemini-2.5-flash-image` in YAML. | Align fallback to read from `model_capabilities.yaml` (fallback `google/gemini-2.5-flash-image`). |
| F10 | **Medium** | [ConfigScreen.tsx](file:///home/sarakb/projects/clawupload/client/src/screens/ConfigScreen.tsx#L85-L96) | Uses `defaultValue` + `onBlur` auto-save: async load doesn't update uncontrolled inputs, mobile keyboards trigger accidental saves, and free-text fields allow typos for niches/channels. | Rewrite as controlled form with grouped sections, dropdowns/switches, dirty indicator, explicit **Save / Revert** bar, and **Reset to defaults** `<dialog>`. |
| F11 | **Medium** | [TopicsScreen.tsx](file:///home/sarakb/projects/clawupload/client/src/screens/TopicsScreen.tsx#L38-L54) | Uses `window.prompt()` and `window.confirm()` (poor/blocked UX on iOS Safari PWAs). | Replace with inline row editing and native `<dialog>` confirmation modal. |
| F12 | **Medium** | [channel.tsx](file:///home/sarakb/projects/clawupload/client/src/state/channel.tsx#L14-L41) | Initial state flashes `"GENERAL"` before `/v1/channels` resolves; `setActive()` silently swallows API failures. | Start with `""` + loading flag; revert selection and surface toast error if `PUT /v1/channels/active` fails. |
| F13 | **Medium** | [App.tsx](file:///home/sarakb/projects/clawupload/client/src/App.tsx#L21-L35) | On a `401` during an active session (token rotated), screens just show raw `401:` badges instead of returning to sign-in. | Add global `onUnauthorized` callback in API client to clear token and transition cleanly to `SignInScreen`. |
| F14 | **Medium** | [global.css](file:///home/sarakb/projects/clawupload/client/src/styles/global.css), [AppShell.css](file:///home/sarakb/projects/clawupload/client/src/components/AppShell.css), [manifest.webmanifest](file:///home/sarakb/projects/clawupload/client/public/manifest.webmanifest) | Raw `rgba(...)` values outside `tokens.css`; missing `safe-area-inset-bottom` for iPhone Home Indicator; missing `prefers-reduced-motion`, `:active` press state, and `aria-live` toasts; `"icons": []` in manifest. | Tokenize all colors in `tokens.css`, add 8-state interactions, safe-area padding, `<dialog>` + toast primitives, and generate minimal SVG/PNG PWA icons. |
| F15 | **Low** | [run.sh](file:///home/sarakb/projects/clawupload/run.sh#L27-L44) | Rebuilds Docker image on every single `./run.sh` call; `"${@/--with-tts/}"` leaves an empty `""` argument. | Cleanly filter `--with-tts` via array loop; support `SKIP_BUILD=1` (document both) and fix README's orphaned `### 2. Configure Environment` heading & missing server/PWA/farmer/movie/test run sections. |
| F16 | **Low** | [core/state.py](file:///home/sarakb/projects/clawupload/app/core/state.py#L69-L75) | `_save()` writes directly to `output/studio_state.json` (not atomic). With the scheduler polling while API writes, a partial read could fall back to defaults. | Write atomically via temp file + `os.replace()` (prevents torn JSON reads!). |

---

## 2. Quantified Frontend ↔ Backend Integration Gap Inventory

**Observed counts** across [control_api/main.py](file:///home/sarakb/projects/clawupload/app/control_api/main.py) (45 HTTP routes), [client/src/api/client.ts](file:///home/sarakb/projects/clawupload/client/src/api/client.ts) (37 methods), and [app/cli/main.py](file:///home/sarakb/projects/clawupload/app/cli/main.py) (32 CLI commands):

### Summary Count: **19 remaining frontend integrations** (backend/CLI already exists)

| Category | Count | Specific Items Missing From UI |
|---|---:|---|
| **`client.ts` methods declared but NEVER called in any screen** | **7** | `catalogChannels()`, `publishCatalogStats()`, `cinemaCatalogStats()`, `secrets()`, `appendSecret()`, `activateSecret()`, `retireSecret()` |
| **Backend HTTP endpoints missing from `client.ts` & UI** | **1** | `GET /v1/catalog/playlists` (playlist names, `youtube_playlist`, category, tags, `topics_file`) |
| **Existing API request fields ignored by UI forms** | **6** | `Produce`: `from_file` toggle, `num_scenes`, `num_images`, `include_music` (plus `prompt_override` & `music_path` if added to `ProduceRunRequest`). `Cinema`: `profile` (`movie_16x9`/`movie_9x16`), `duration` (hardcoded `120`!), `review_only` (hardcoded `true` — cannot render MP4 from UI!), `series`, `Approve` **`Reject`** button (`rejected: true`), and `shot_list` viewer. |
| **CLI / `StudioState` capabilities not yet exposed over HTTP + UI** | **5** | (1) `cleanup` (`clear_pipeline_temps()`), (2) `config reset`, (3) `diagrams status` / `sync`, (4) `universe series add`, (5) `infrastructure.redis_url`, `infrastructure.celery_broker_url`, Cinema runtime knobs (`continuity_mode`, `visual_backend`, `require_script_approval`, `comfyui_base_url`, model IDs), and **Shorts Farmer timer/window/keep-alive** + per-channel `playlists.yaml` metadata editor. |

> **Explicitly NOT in scope here (unfinished roadmap phases):** movie YouTube upload + episode ledger (M3), per-character dialogue TTS / `cinema_shots` (M3), SRT/thumbnail/J-L polish (M5), vision shot reviewer (M6/M7), ComfyUI clip workflow (M7), live Tailscale VPS phone verification (P5/P6).

---

## 3. Architectural Decisions & Pre-Mortem (`right-interaction`)

### Per-Channel Profile Isolation Matrix (Core Product Invariant)

Switching the active channel in the header (or passing `--channel`) selects a completely isolated channel profile with the same features and zero cross-channel bleed:

| Concern | Isolation Mechanism |
|---|---|
| **Credentials & keys** | `output/channels/<CH>/` (`client_secrets.json`, `youtube_token.json`, `openrouter.key`; fallback to `.env` / root files only for legacy setup). |
| **Execution env & concurrency** | Dedicated child `subprocess.Popen` per run with isolated `env` (never mutates `control_api`'s `os.environ`). Different channels run concurrently; duplicate run on the *same* channel returns `409`. |
| **Temp, checkpoint & outputs** | Per-channel paths when `CLAWUPLOAD_CHANNEL_SCOPE=<CH>` is set: `temp/channels/<CH>/run_state.json`, `temp/channels/<CH>/{images,audio,clips,scripts}`, `output/channels/<CH>/{shorts,long,voice_cache}`. Legacy paths remain untouched when unset (backward compatible with existing tests/CLI). |
| **Topics queue & history** | `topics/shorts_<CH>.txt` and `output/topics_processed_<ch>.csv`. |
| **Playlist routing & ID cache** | Matching entry in `app/configs/playlists.yaml` + per-channel `output/playlist_cache.json[<CH>]`. |
| **Shorts Farmer schedule** | `scheduler.channels.<CH>` (own `enabled`, `mode`, `interval_minutes`, `cron`, `active_window`, `keep_alive`, `max_runs_per_day`, `runs_today`, `last_run_at`, `last_error`). |
| **Channel-scoped studio settings** | `channel_profiles.<CH>` overrides for `voice`, `audio`, `shorts`, `long`, `runtime_overrides` (falling back to top-level defaults when unset — e.g. shared VPS `infrastructure.redis_url`). |

### Shorts Farmer Timer & Keep-Alive Design (Per-Channel & Strictly User-Controlled)

Because each channel is its own full profile, **every scheduling setting lives independently under `scheduler.channels.<CHANNEL_ID>`**. Switching the active channel in the PWA header immediately loads and edits that channel's own Farmer timer, window, keep-alive, daily cap, and run counters — **without** overwriting or pausing other enabled channels.

`scheduler.enabled` remains strictly a **global master kill-switch** (default `false`) for backward compatibility with `studio scheduler enable|disable` and emergency "pause all farmers". **Nothing auto-enables and nothing auto-stops unless the user explicitly configures it.**

```mermaid
flowchart LR
  UI["PWA Farmer Controls (active channel) / CLI"] -->|"PUT /v1/scheduler {channel, ...}"| API["control_api"]
  API -->|"atomic write (os.replace)"| State["output/studio_state.json\nscheduler.channels.<CH>"]
  Sched["scheduler container (idle loop, 15s poll)"] -->|"reloads every channel profile"| State
  Sched -->|"writes per-channel status every 15s"| HB["output/scheduler_heartbeat.json"]
  API -->|"reads per-channel liveness + next_runs"| HB
  Sched -->|"enqueues shorts_<CH> when in CH window & cap"| Redis["Redis + Celery worker"]
  Redis -->|"apply_channel_credentials(CH) + ShortsPipeline"| YT["YouTube Upload (CH)"]
```

**Schema in `StudioState.scheduler`** (strictly user-controlled; no hidden auto-stop):

```json
"scheduler": {
  "enabled": false,
  "channels": {
    "TOPICSDIGEST": {
      "enabled": false,
      "mode": "interval",
      "interval_minutes": 360,
      "cron": null,
      "active_window": {
        "enabled": false,
        "start": "09:00",
        "end": "21:00",
        "days": ["mon", "tue", "wed", "thu", "fri", "sat", "sun"],
        "timezone": "Asia/Kathmandu"
      },
      "keep_alive": {
        "mode": "manual",
        "expires_at": null,
        "duration_hours": null
      },
      "max_runs_per_day": 0,
      "skip_if_paused": true,
      "runs_today": 0,
      "runs_today_date": null,
      "last_run_at": null,
      "last_error": null
    }
  }
}
```

> **User-control invariants:**
> - `enabled: false` globally **and** per channel until explicitly switched on by the user.
> - `keep_alive.mode: "manual"` by default — **no hidden 7-day auto-stop**. Auto-stop activates **only** when the user selects `Duration` (e.g. `24h`, `3d`, `7d`, `30d`, or custom hours) or `Stop at date/time`.
> - `active_window.enabled: false` and `max_runs_per_day: 0` (unlimited) by default — the user turns on any window or daily cap they want.
> - One channel's `runs_today`, `expires_at`, `active_window`, or exhausted topic queue **never** blocks or affects another channel.

**Pre-mortem — How could this fail 3 weeks later?**
1. **Torn JSON between API write and Scheduler poll** → Closed by atomic temp-write + `os.replace()` in `StudioState._save()`.
2. **Concurrent subprocesses overwriting temp files or `short.mp4`** → Closed by per-channel working dirs (`temp/channels/<CH>/...`, `output/channels/<CH>/...`) + per-channel lock (blocks duplicate run for *same* channel only).
3. **Midnight-crossing window** (e.g. `22:00`–`02:00`) → Handle both `start <= end` and wrap-around `start > end` explicitly, tested in unit tests.
4. **Overlapping ticks when `interval_minutes` is short** → Enforce minimum `interval_minutes >= 15` (warn below `60`), `coalesce=True`, `max_instances=1` per `shorts_<CH>` job in APScheduler; Celery worker runs with isolated channel env & dirs.
5. **Timezone / DST drift** → Store IANA timezone per channel (defaults to host TZ or `UTC`, editable in UI); compute each channel's `runs_today_date` and `active_window` in that channel's exact `ZoneInfo`.
6. **Stale `control_api` vs `scheduler` container state** → Heartbeat (`output/scheduler_heartbeat.json`) stores global `updated_at` plus per-channel `status_label` & `next_run`; stale after `45s`. UI shows both global process state (`Live` / `Global off` / `Container offline`) and the active channel's state (`Running`, `Disabled`, `Outside window`, `Stopped (user timer expired)`, `Daily cap hit`, `Topics empty`).
7. **Switching header channel expectation** → Switching the header dropdown changes which channel profile you are **viewing & editing** (it does *not* kill background timers or active runs for other already-enabled channels). An **"All channel schedules"** summary list makes that crystal clear.

### Full UI Configurability Without Editing `.env` or YAML Manually

- **Non-secret studio knobs** (`StudioState`): Voice, Audio/Music, Long scene defaults, Shorts max duration / scene defaults, Uploads (`pause`, `dry_run`, `max_uploads_per_run`), Infrastructure URLs (`redis_url`, `celery_broker_url`), **Cinema defaults** (`continuity_mode`, `visual_backend`, `require_script_approval`, `comfyui_base_url`, `script_model`, `image_model`, `video_model` — with process env still overriding when explicitly set), and **Shorts Farmer schedule**.
- **Playlist profile editor** (`app/configs/playlists.yaml`, scoped safely via atomic write + `_cached_config.cache_clear()`): Edit per-channel `youtube_playlist`, `category_id`, `tags`, `style`, `title_template`, `description_template`, `topics_file` — showing clearly right next to the channel ID what playlist name uploads will target (directly solving the `TOPICSDIGEST` vs `TECH` confusion!).
- **Maintenance actions** (HTTP + UI + CLI parity): `POST /v1/maintenance/cleanup`, `POST /v1/config/reset` (with `<dialog>` confirm), `GET /v1/diagrams`, `POST /v1/diagrams/sync`, `POST /v1/cinema/universes/{id}/series`.
- **Secrets stay strictly write-only / redacted:** `output/channels/<CH>/` (primary UI) + optional collapsed **Advanced: Legacy Omni Profiles** section on `Secrets` (or read-only status + add/activate/retire, reusing the 4 existing unused `client.ts` methods!).

---

## 4. Minimal, Interactive Frontend Product Design

### Design Principles
- **Calm, minimal dark studio remote** — one clear primary action per card, generous 4px-grid breathing room, progressive disclosure (`<details>` accordions for advanced fields so phone screens stay uncluttered).
- **Zero raw technical leakage** — human labels everywhere, live playlist preview chip on Produce (`TOPICSDIGEST → TopicsDigest Shorts`), explicit inline validation, zero `window.prompt()` / `window.confirm()`, zero `JSON.stringify` dumps.
- **Accessible & mobile-native (Modern Web Guidance):**
  - Reusable `<ConfirmDialog>` built on native `<dialog>` (Escape + backdrop light-dismiss, focus trap/return).
  - Accessible toggle switches (`role="switch"` / native `switch` attribute with CSS fallback in `tokens.css` variables).
  - Sticky bottom **Save / Revert** bar on dirty Config/Farmer edits (never surprise `onBlur` saves on mobile!).
  - Toast notification banner with `aria-live="polite"` for success/failure feedback.
  - `padding-bottom: env(safe-area-inset-bottom)` for iPhone Home Indicator, `min-height: 44px` touch targets, `prefers-reduced-motion: reduce` guard, and skeleton loading rows.
  - Full 8-state machine on interactive controls (Idle, Hover, Focus, Pressed, Loading, Success, Failure, Disabled).

### Information Architecture (keeps locked 5-item phone bottom nav!)

| Primary Route | Redesign Summary (Minimal & Interactive) |
|---|---|
| **Home** `/` | Readiness strip (single-line status pills: OpenRouter · OAuth · Voice · Redis · Farmer countdown). Compact 4-card metrics incl. **Catalog Stats** (`publishCatalogStats` / `cinemaCatalogStats`). **Active Run Dock** (auto-polling every 2s while running). Quick actions: *Run next Short*, *Pause/Resume uploads*, *Farmer on/off*. |
| **Topics** `/topics` | Segmented tab: **Pending (`N`) | Processed (`M`)**. Search/filter bar. Quick-add bar (`Enter` to add, optional `images=N` chip). **Inline row edit** + `<ConfirmDialog>` delete + one-tap Unmark + **Bulk paste** drawer. |
| **Produce** `/produce` | Segmented switch: **Shorts | Long**. Live target summary chip (`Channel: TOPICSDIGEST → Playlist: TopicsDigest Shorts`). Shorts: `From topics file | Single topic` toggle + optional `prompt_override`, `num_images` / `num_videos`, music toggle/picker. Long: niche dropdown, `num_scenes`/`num_images` sliders, topic/prompt override, music toggle. **Dry run** toggle. Disabled with clear inline reason + link to fix. |
| **Cinema** `/cinema` | Clean 2-tab layout: **Universes | Runs**. Universes: selector, create-universe form (always with aspect + style!), add character, **add series**, generate portrait ref. Runs: selectable cards with QC badge, **Approve AND Reject** buttons for `Story`/`CanonRefs`/`Board`/`Picture`, shot-list preview (`<details>`), **profile (`16:9`/`9:16`) + duration + `review_only` toggle** (so users can actually render MP4s, not just plan!), multi-character picker, and Resume. |
| **More** `/more` | Clean card list with live badges → **Setup**, **Automation (Farmer Timer)**, **Health & Catalog**, **Config**, **Secrets & Channels**, **Maintenance**, **Connection**. |
| **Automation / Health** `/more/health` | Top **Shorts Farmer Timer Card (for active header channel)**: Global master kill-switch + active channel enable switch, live heartbeat badge (`Running / Disabled / Outside window / Expired / Daily cap hit / Topics empty / Container offline`), **Interval preset chips** (`1h`, `2h`, `4h`, `6h`, `12h`, `24h`, custom), **Active Window** (`09:00`–`21:00`, day-of-week pills, timezone), **Keep-Alive duration** (`24h`, `3d`, `7d`, `30d`, `Forever`), **Max runs/day**, and **next 3 scheduled run previews** for this channel. Directly below: compact **"All channel schedules"** table (tap any channel row to switch header channel and edit its profile). Below: Voice, Redis, Continuity pairing table, Catalog stats. |
| **Config** `/more/config` | Grouped `<details>` sections (all controlled inputs + sticky Save/Revert bar): **Channel & Playlists** (channel dropdown + editable `playlists.yaml` card per channel showing playlist name, category, style, tags, templates), **Shorts**, **Long-Form**, **Voice & Audio** (dropdown for music files discovered from `assets/music/`!), **Cinema & Models**, **Uploads & Safety**, **Infrastructure**. Footer: *Reset defaults* (`<ConfirmDialog>`). |
| **Secrets** `/more/secrets` | Primary: **New channel** (name + `client_secrets.json` upload + optional OpenRouter key + Connect YouTube + paste URL/code) and **Selected channel keys** (redacted status). Collapsible `<details>`: **Advanced — Legacy Omni Profiles** (wired to the 4 existing unused `client.ts` methods). |
| **Maintenance** *(inside `/more/health` or `/more/config`)* | One-tap **Clear pipeline temps** (`cleanup`), **Sync architecture diagrams** (`diagrams sync`), and **List diagrams** (`diagrams status`). |

---

## 5. Decisions Confirmed & Remaining Question

### Confirmed by User
- **Concurrent multi-channel runs (previously Q2):** Use **isolated per-run subprocesses + per-channel temp/output/checkpoint dirs** so different channels run simultaneously with zero cross-channel credential or file clobbering (only duplicate runs on the *same* channel return `409 Conflict`).
- **Strictly user-controlled Shorts Farmer (previously Q3):** Default `enabled: false` globally and per channel, and default `keep_alive.mode: "manual"` (**no hidden auto-stop**). Auto-stop activates only when the user explicitly selects a duration or end date/time.
- **Full per-channel profile isolation:** Switching the active channel loads that channel's isolated credentials, topics, playlist, cache, scheduler profile, and runtime/voice/audio settings.

> [!IMPORTANT]
> **Only 1 remaining question (Q1 clarified):**
>
> **Omni Profiles (`output/operator_secrets.json`) vs. Per-Channel Folders (`output/channels/<CHANNEL>/`):**
> Yes — Omni (`secrets_store.py`) is an older append-only store of named secret bundles (`OPENROUTER_API_KEY`, `YOUTUBE_ACCESS_TOKEN_JSON`, optional `channel` label, plus any extra mirror env keys). Later, `new_channel_setup_148d00c9.plan.md` added **per-channel folders** (`output/channels/<CHANNEL>/`) as the primary UI on `SecretsScreen.tsx`, leaving the 4 Omni API routes unused in the UI.
> - **(a) Recommended:** Keep `output/channels/<CHANNEL>/` as the **primary** per-channel Secrets UI (with optional extra per-channel env key/value file `env.json` if you need mirrored env keys per channel), **and** put a collapsed **"Advanced: Legacy Omni Profiles"** section on `SecretsScreen.tsx` so existing Omni bundles remain viewable/usable from the UI.
> - **(b)** Keep Omni API-only and put all mirrored keys exclusively inside `output/channels/<CHANNEL>/`.

---

## 6. Proposed Changes (Ordered by Layer)

### Component 1 — Core State, Channel Unification & Playlist Cache Isolation

#### [MODIFY] [state.py](file:///home/sarakb/projects/clawupload/app/core/state.py)
- Default `scheduler.enabled` to `False` (global master kill-switch) and initialize `scheduler.channels: {}`. Define `DEFAULT_CHANNEL_SCHEDULER` template (`enabled`, `mode`, `interval_minutes`, `cron`, `active_window`, `keep_alive`, `max_runs_per_day`, `skip_if_paused`, `runs_today`, `runs_today_date`, `last_run_at`, `last_error`) — each channel owns its full independent profile under `scheduler.channels.<CHANNEL_ID>`.
- Add `active_configurations.active_channel_id: None`; change `shorts.default_channel` default from `"TECH"` to `None`.
- Add `cinema` defaults (`continuity_mode`, `visual_backend`, `require_script_approval`, `comfyui_base_url`, `script_model`, `image_model`, `video_model`) and `shorts.max_duration_seconds: 180` / `default_num_scenes: 6` / `default_num_images: 4`.
- Make `_save()` atomic (temp file in same directory + `os.replace()`).

#### [MODIFY] [main.py](file:///home/sarakb/projects/clawupload/app/main.py) & [cli/main.py](file:///home/sarakb/projects/clawupload/app/cli/main.py)
- Resolve default channel via `active_channel_id` → `CLAWUPLOAD_ACTIVE_CHANNEL` → `shorts.default_channel` (no hardcoded `"TECH"`).
- Update `studio scheduler status|enable|disable` to accept optional `--channel CH` (without `--channel`, toggles/shows global kill-switch + all channels) and add `studio scheduler configure --channel CH` (`--interval-minutes`, `--window-start`, `--window-end`, `--days`, `--timezone`, `--keep-alive-hours`, `--max-runs-per-day`, `--enable/--disable`).

#### [MODIFY] [playlist_manager.py](file:///home/sarakb/projects/clawupload/app/services/youtube/playlist_manager.py)
- Key `output/playlist_cache.json` by active channel (`{CHANNEL: {title: id}}`) with graceful fallback migration for legacy flat entries.

#### [MODIFY] [config.py](file:///home/sarakb/projects/clawupload/app/core/config.py)
- Add `update_playlist_profile(playlist_type, key, updates)` (validates fields, writes `playlists.yaml` atomically, clears `_cached_config`).

#### [MODIFY] [image_generator.py](file:///home/sarakb/projects/clawupload/app/services/media/image_generator.py)
- Read default image model from `model_capabilities.yaml` (fallback `google/gemini-2.5-flash-image`) so Python and YAML agree.

---

### Component 2 — Shorts Farmer Scheduler Engine (No Crash-Loop + Timer/Window/Keep-Alive)

#### [NEW] [schedule_policy.py](file:///home/sarakb/projects/clawupload/app/scheduler/schedule_policy.py)
- Pure, thoroughly unit-tested **per-channel** functions:
  - `get_channel_schedule(state_scheduler, channel)` (merges stored `scheduler.channels.<CH>` with safe disabled default).
  - `validate_channel_schedule(cfg)` (min interval `15m`, valid `HH:MM`, valid IANA timezone, `max_runs_per_day >= 0`).
  - `is_within_active_window(cfg, now_utc)` (handles midnight wrap-around and day-of-week filters in that channel's timezone).
  - `is_keep_alive_active(cfg, now_utc)` (checks that channel's `expires_at`).
  - `compute_next_runs(cfg, now_utc, count=3)` (used by BOTH scheduler and UI preview for that channel!).
  - `heartbeat_path()` + `read_heartbeat()` + `write_heartbeat()` (`output/scheduler_heartbeat.json`, global timestamp + per-channel status map, stale threshold `45s`).

#### [MODIFY] [scheduler.py](file:///home/sarakb/projects/clawupload/app/scheduler/scheduler.py) & [scheduler/main.py](file:///home/sarakb/projects/clawupload/app/scheduler/main.py)
- Replace exit-on-disabled crash-loop with a persistent 15s control loop that:
  1. Reloads `StudioState` from disk every tick (detects UI/CLI changes with zero container restart!).
  2. Iterates every channel in `scheduler.channels` independently (plus optional `playlists.yaml` cron fallback).
  3. Checks each channel's `keep_alive.expires_at`; auto-sets *only that channel's* `enabled = False` when expired.
  4. Starts/reloads/removes per-channel APScheduler jobs (`shorts_<CHANNEL>`) dynamically using that channel's `interval_minutes` or `cron`.
  5. Skips enqueuing a channel when global `scheduler.enabled` is false, channel `enabled` is false, outside *that channel's* `active_window`, `pause_all_uploads` is true, *that channel's* `runs_today >= max_runs_per_day`, or *that channel's* topic queue is exhausted.
  6. Writes `output/scheduler_heartbeat.json` (global + per-channel status/next_run/last_error) every tick.

#### [MODIFY] [tasks.py](file:///home/sarakb/projects/clawupload/app/services/queue/tasks.py)
- Call `apply_channel_credentials(channel)` before running `ShortsPipeline` so Celery workers load `output/channels/<CH>/` keys.

---

### Component 3 — Control API Expansion (Full UI Configurability + Single-Run Guard)

#### [MODIFY] [constants.py](file:///home/sarakb/projects/clawupload/app/core/constants.py) & [checkpoint.py](file:///home/sarakb/projects/clawupload/app/utils/checkpoint.py)
- When `CLAWUPLOAD_CHANNEL_SCOPE=<CH>` is set (by Control API subprocesses and Celery worker tasks), resolve temp, checkpoint, voice cache, and output dirs under `temp/channels/<CH>/...` and `output/channels/<CH>/{shorts,long,voice_cache}` so concurrent different channels never clobber each other's files. Keep legacy root paths unchanged when unset (100% backward compatible).

#### [NEW] [run_worker.py](file:///home/sarakb/projects/clawupload/app/services/control_plane/run_worker.py)
- Thin CLI entrypoint invoked via `subprocess.Popen` from `POST /v1/runs` with an isolated child `env` (channel's own `OPENROUTER_API_KEY`, `YOUTUBE_ACCESS_TOKEN_JSON_<CH>`, `CLAWUPLOAD_ACTIVE_CHANNEL`, `CLAWUPLOAD_CHANNEL_SCOPE=<CH>`), updating `control_runs.json` on completion/failure.

#### [MODIFY] [control_api/main.py](file:///home/sarakb/projects/clawupload/app/control_api/main.py) & [setup_status.py](file:///home/sarakb/projects/clawupload/app/services/control_plane/setup_status.py)
- Expand `CONFIG_ALLOWLIST` and grouped `CONFIG_FIELDS` metadata (`group`, `label`, `kind`, `options`, `min`, `max`, `help`) to cover all non-secret studio knobs scoped to the active channel profile `channel_profiles.<CH>.*` (falling back to top-level defaults; hide deprecated `shorts.default_channel`).
- Replace background threads in `POST /v1/runs` with `subprocess.Popen` launching `run_worker.py` with isolated child `env` + `CLAWUPLOAD_CHANNEL_SCOPE=<CH>`. Block only a duplicate active run for the **same** channel (`409 Conflict`); **different channels run concurrently safely**. Support `prompt_override`, `music_path`, and `dry_run` on `ProduceRunRequest`.
- Upgrade `GET /v1/scheduler?channel=<CH>` & `PUT /v1/scheduler` (keep `POST /v1/scheduler` for backward compatibility): return global `enabled` kill-switch, active/requested channel's full schedule profile, per-channel heartbeat + `status_label` + `next_runs` preview, and an `all_channels` summary list; validate & persist updates strictly under `scheduler.channels.<CH>` (or global `enabled` via `PUT /v1/scheduler/global` / `POST /v1/scheduler`).
- Add endpoints:
  - `GET /v1/catalog/music` (lists actual tracks under `assets/music/` for dropdown selection)
  - `PUT /v1/catalog/playlists/{kind}/{key}` (edits playlist profile metadata safely)
  - `POST /v1/cinema/universes/{id}/series` (wraps `UniverseRegistry.add_series`)
  - `POST /v1/config/reset`
  - `POST /v1/maintenance/cleanup` (wraps `clear_pipeline_temps()`)
  - `GET /v1/diagrams` & `POST /v1/diagrams/sync`
- Add `client/public/` SVG+PNG PWA icons (`icon-192.png`, `icon-512.png`) and reference them in `manifest.webmanifest`.

---

### Component 4 — Minimal Interactive Frontend Product Redesign (`client/`)

#### [MODIFY] [tokens.css](file:///home/sarakb/projects/clawupload/client/src/styles/tokens.css), [global.css](file:///home/sarakb/projects/clawupload/client/src/styles/global.css), [AppShell.css](file:///home/sarakb/projects/clawupload/client/src/components/AppShell.css)
- Move all raw `rgba(...)` values into CSS variables in `tokens.css`; add spacing/surface/switch/dialog tokens, `safe-area-inset-bottom`, `min-height: 44px` tap targets, `:active` spring press, and `prefers-reduced-motion: reduce`.

#### [NEW] Reusable UI Primitives (`client/src/components/`)
- `ConfirmDialog.tsx` — native `<dialog>` confirmation (Esc + backdrop dismiss).
- `Toast.tsx` — `aria-live="polite"` feedback banner.
- `Switch.tsx` — accessible toggle switch (`switch` attribute + styled checkbox fallback).
- `SegmentedControl.tsx` — clean 2-option segmented tabs (`Pending/Processed`, `Shorts/Long`, `Universes/Runs`).
- `FarmerTimerPanel.tsx` — minimal interactive per-channel Shorts Farmer timer (bound to active header channel!), global master kill-switch, interval chips, active time window, keep-alive expiration, max/day cap, heartbeat pill, next 3 run previews, and compact **All channel schedules** switcher table.
- `PlaylistEditorPanel.tsx` — clean per-channel/niche `playlists.yaml` editor showing exact YouTube playlist target.

#### [MODIFY] Screens & API Client
- `client/src/api/client.ts` — add global `onUnauthorized` callback + typed methods for `catalogPlaylists`, `catalogMusic`, `updatePlaylist`, `updateScheduler`, `createCinemaSeries`, `resetConfig`, `cleanupTemps`, `listDiagrams`, `syncDiagrams`.
- `client/src/state/channel.tsx` — remove `"GENERAL"` flash; surface errors via toast.
- `client/src/screens/` — redesign `StatusScreen`, `TopicsScreen` (inline edit + bulk paste + `<ConfirmDialog>`), `ProduceScreen` (playlist preview chip + all Shorts/Long options + dry run), `CinemaScreen` (`Universes/Runs` tabs + `profile`/`duration`/`review_only`/Reject/shot list/series), `HealthScreen` (embeds `FarmerTimerPanel` + catalog stats + maintenance), `ConfigScreen` (controlled grouped `<details>` + sticky Save/Revert), `SecretsScreen` (optional OpenRouter in New Channel + collapsed Omni section per Open Question 1), `MoreScreen` (links + badges).

---

### Component 5 — Complete README Runbook & `run.sh` Polish

#### [MODIFY] [run.sh](file:///home/sarakb/projects/clawupload/run.sh)
- Fix `--with-tts` arg stripping (array loop so no stray empty arg is passed) and add `SKIP_BUILD=1` support.

#### [MODIFY] [README.md](file:///home/sarakb/projects/clawupload/README.md)
- Replace fragmented bottom sections (fixing orphaned `### 2. Configure Environment`) with a single, clean **"How to Run Every Part of ClawUpload"** guide covering:
  1. Prerequisites & `.env` setup (and zero-`.env` per-channel mode)
  2. YouTube OAuth setup (CLI script vs PWA **More → Setup**)
  3. **Run the Control API server** (Docker Compose `control_api` AND local `venv` dev)
  4. **Run / build the `client/` PWA** (`npm run dev` proxy AND `npm run build` served at `/app/`, Tailscale MagicDNS access, phone Add to Home Screen)
  5. **Run Shorts, Long-form, and Movie / Universe pipelines** (CLI flags, interactive mode, `SKIP_BUILD=1 ./run.sh ...`)
  6. **Run the Shorts Farmer stack** (`redis`, `worker`, `scheduler` — Docker Compose, enabling/configuring interval, active window & keep-alive via UI or CLI)
  7. **Run Laptop XTTS server** (over Tailscale + `--with-tts` GPU Compose profile) & optional ComfyUI
  8. **Run Tests, Verification Gate & Diagram Sync** (`bash harness/verify.sh`, `pytest`, `./run.sh diagrams sync|status`)
  9. **All Services & Ports Table** (`control_api :8080`, `vite dev :5173`, `xtts :8020`, `redis :6379`)
- Also update `docs/OPERATIONS_MANUAL.md` and `harness/state/CONTROL_PLANE_UI.md` for the new Farmer Timer & UI config controls (keep `phases.json` phase statuses unchanged — do **not** mark remaining M3–M7/P6/P9 items done).

---

## 7. Verification Plan

### Automated Tests (TDD First)
1. `tests/test_scheduler/test_schedule_policy.py` — per-channel isolation (channel A cap/expiry/window never affects channel B), interval validation (`<15m` rejected), normal & midnight-crossing windows, day-of-week filter, per-channel timezone handling, keep-alive expiry auto-disable, `max_runs_per_day`, `compute_next_runs()`, heartbeat staleness.
2. `tests/test_scheduler/test_scheduler_loop.py` — idle disabled loop does not crash/exit; reloads changed config; `tasks.py` calls `apply_channel_credentials(channel)`.
3. `tests/test_services/test_playlist_cache_multi_channel.py` — two channels sharing `"Mind Bending Ideas"` get independent cached playlist IDs; legacy flat cache migrates cleanly.
4. `tests/test_core/test_channel_single_source.py` — `active_channel_id` wins across `app/main.py`, `cli/main.py`, and `channel_discovery.py`; atomic `StudioState._save()`.
5. `tests/test_control_api/test_ui_config_expansion.py` — `PUT /v1/scheduler`, `GET /v1/catalog/music`, `PUT /v1/catalog/playlists/{kind}/{key}`, `POST /v1/runs` subprocess env isolation (two different channels allowed concurrently; same channel duplicate returns `409 Conflict`), `POST /v1/maintenance/cleanup`, `POST /v1/config/reset`, `POST /v1/cinema/universes/{id}/series`.
6. Run `bash harness/verify.sh` (strict: Ruff, MyPy, `client` `tsc --noEmit`, 7 fitness sensors, full pytest, CLI smoke) + `cd client && npm run build`.

### Manual & Browser Verification
1. Launch Control API + built PWA locally on `http://127.0.0.1:8080/app/` with an isolated test store.
2. Inspect desktop (`1280×800`) and phone (`390×844`) viewports: verify zero horizontal overflow, clean spacing, accessible focus rings, `<ConfirmDialog>` Esc/backdrop close, toast announcements, controlled Config Save/Revert, **Shorts Farmer Timer** preset/window/keep-alive preview, **Produce** live playlist chip (`TOPICSDIGEST → TopicsDigest Shorts`), **Topics** inline edit, **Cinema** `Universes`/`Runs` tabs + Reject button, and `Secrets` redacted status.
3. Verify `docker compose config` parses cleanly (no Compose interpolation errors or missing mounts).
