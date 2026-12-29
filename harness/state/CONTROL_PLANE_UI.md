# Control plane UI contract

The PWA in `client/` is a **studio remote** for phone and desktop on Tailscale. It is not a JSON debug console and not a video editor.

Phase truth: [`phases.json`](phases.json) `product_invariants.control_plane_ui` and `microcontrollers[]` (`ui_route`, `primary_apis`, `pwa_acceptance`).

## Operator jobs (no CLI required)

1. Unlock with the bearer password. On the same origin as the Control API, the URL is already known.
2. Finish Setup: keys, active channel, voice, music (scoped to the header channel).
3. See Health & Farmer: Redis, OpenRouter, YouTube OAuth, XTTS or gTTS, ComfyUI, pause, continuity, maintenance, and per-channel Shorts Farmer timer/window/keep-alive + global kill-switch + all-channel schedule summary.
4. Audit, search, bulk-import, inline-edit, and delete a channel topic queue.
5. Start Shorts or Long with live `Channel → Playlist` preview, prompt/script override, scene/image counts, music picker, and watch run stage.
6. Cinema: create a universe, add series arcs and characters, generate portraits, pick multiple characters/outfits, toggle `review_only`, approve or reject gates, inspect `shot_list`, and resume.
7. Switch channel and manage isolated folder credentials (`output/channels/<CHANNEL>/` including optional `env.json`) without seeing raw secrets.
8. Change allowlisted StudioState knobs (per-channel overrides + global) with Save/Revert bar, Reset defaults dialog, and edit `playlists.yaml` profiles.

## Phone IA

Primary bottom nav: **Home · Topics · Produce · Cinema · More**.

More contains Setup, Health & Farmer, Config, Secrets, Connection.

Desktop sidebar groups: Studio / Publish / Cinema / System. Connection must be reachable on phone.

## Screen contracts

| Screen | Route | Must show | Must not |
|--------|-------|-----------|----------|
| Connection | `/settings` | Bearer password (surfaces exact server `401` detail; probes fast `/v1/channels`); remote URL only when the page is not served by this API | Commit secrets; mask missing server token as wrong password |
| Setup | `/more/setup` | Read-only channel-scoped checklist (`api.setup(active)`) with human labels + direct action links (`Open Secrets`, `Voice settings`, `Music settings`) | Dotted StudioState keys; duplicate channel dropdown or credential panels |
| Health & Farmer | `/more/health` | Per-channel Farmer timer panel (global kill-switch, interval/cron, active window, keep-alive, daily cap, next runs, all-channel table), read-only **Colab Compute Hub** card (`GET /v1/compute-hub/status`: online/GPU, local AI skipped, OpenRouter failover, pending/running/done/failed counts), Redis, OAuth, voice, continuity, cleanup & diagram sync | JSON dump as primary view; auto-enabling timers; tunnel controls |
| Home | `/` | Channel readiness strip, farmer status link, voice, Redis, Shorts/Long + catalog stats, recent runs | `JSON.stringify` as the only view |
| Topics | `/topics` | `Pending`/`Processed` tabs, search, inline edit, `<dialog>` confirm delete, bulk paste, unmark, exhausted | Invent RSS topics; `window.prompt`/`window.confirm` |
| Produce | `/produce` | `Shorts`/`Long` tabs, live `Channel → Playlist` chip, `from_file`, `topic`, `prompt_override`, scene/image counts, music toggle/picker, auto-poll run dock | Free-text-only channel with no catalog; fake dry-run claim |
| Cinema | `/cinema` | `Universes`/`Runs` tabs, create universe, add series/character, multi-char cast/outfit picker, portrait gen, `profile`, `duration`, `review_only`, `shot_list`, approve/reject, resume | Require typing run ids from memory |
| Config | `/more/config` | Grouped `<details>` channel-scoped allowlisted knobs, dropdowns for niches/music, sticky Save/Revert bar, Reset defaults `<dialog>`, `PlaylistEditorPanel` (`playlists.yaml`) | Secrets; dotted keys as labels |
| Secrets | `/more/secrets` | Single place for channel creation + per-channel folder credentials (`output/channels/<CHANNEL>/`: OAuth client, YouTube connect, OpenRouter key, optional `env.json`) | Raw keys |

Legacy routes `/infra`, `/more/voice`, and `/more/scheduler` redirect to Health & Farmer.

## Complementary widgets

- Global channel switcher (`GET /v1/channels`, `PUT /v1/channels/active`) with error rollback + toast
- Native `<dialog>` confirmation (`ConfirmDialog`), `Switch`, `SegmentedControl`, `Toast` (`aria-live="polite"`)
- Per-channel `FarmerTimerPanel` and `PlaylistEditorPanel`
- Auto sign-out on 401 via `setUnauthorizedHandler`
- Container-queried responsive tables, `44px` coarse-pointer tap targets, `safe-area-inset-bottom`, `prefers-reduced-motion`

## Design

Use tokens in `client/src/styles/tokens.css`, 4px grid, 8-state controls, spring easing. No raw hex or RGBA outside `tokens.css`.
