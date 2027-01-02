# ClawUpload Studio — Brand-Grounded Frontend Redesign Plan

## Goal Description

Redesign the entire `client/` React + Vite PWA around your **ClawUpload arcade-claw logo** ([assets/.html](file:///home/sarakb/projects/clawupload/assets/.html)) — combining its unmistakable warm espresso-charcoal / parchment-cream / vermilion printmaker identity with fast, familiar **creator-studio ergonomics** (inspired by YouTube Studio's navigation density and clarity), an interactive **in-app Guide (`/guide`)**, complete exposure of already-built **Plan 3 & Plan 4** features (incl. `P10` Long-form Topic Queue & Curator, Casting Room chat bubbles, portrait approval cards, traces, and spend caps), and automated CSS token enforcement.

**Design direction in one sentence:** *A solo creator's tactile darkroom & broadcast console — warm matte charcoal surfaces, crisp parchment typography, vermilion play-tile actions, zero frosted-glass blur soup, zero external CDN dependencies (100% self-contained over private Tailscale).*

### Visual Identity Audit & Two-Pass Brand Plan

![ClawUpload logo rendered from assets/.html](/home/sarakb/.gemini/antigravity/brain/1a5fcfb2-803b-46a8-94b5-6f541a0df9d4/clawupload_logo_preview.png)

**Pass 1 — Token System Grounded in the Logo (`assets/.html`)**

Every color is derived from the SVG stamp (`#1B1917`, `#EDE3CF`, `#D9432B`), with every text/surface pair mathematically verified against WCAG 2.1 contrast thresholds:

| Role | Token | Value | Contrast Check |
| :--- | :--- | :--- | :--- |
| Recessed canvas | `--bg-canvas` | `#141210` | `#EDE3CF` ink → **14.67:1 (AAA)** |
| Base ground (exact logo bg) | `--bg-base` | `#1B1917` | `#EDE3CF` ink → **13.76:1 (AAA)** |
| Surface / card / rail | `--bg-surface` | `#23201D` | `#EDE3CF` ink → **12.73:1 (AAA)** |
| Elevated input / hover | `--bg-elevated` | `#2C2824` | matte step, no blur |
| Borders (subtle / strong) | `--border-subtle` / `--border-strong` | `#332E29` / `#474039` | crisp 1px rules |
| Primary ink (exact logo cream) | `--ink-primary` | `#EDE3CF` | **12.73:1 (AAA)** on surface |
| Secondary ink (warm stone) | `--ink-secondary` | `#B5A996` | **7.01:1 (AAA)** on surface |
| Tertiary ink (muted meta) | `--ink-tertiary` | `#968A7A` | **4.79:1 (AA)** on surface |
| Brand mark red (exact logo tile) | `--brand-vermilion` | `#D9432B` | non-text UI **3.70:1** on surface (passes 1.4.11) |
| Primary CTA fill (AA text-safe) | `--brand-vermilion-solid` | `#C83A23` | `#FFF7EA` text → **4.83:1 (AA)** |
| Primary CTA hover / pressed | `--brand-vermilion-hover` / `--active` | `#B6331E` / `#A82E1B` | **5.67:1 / 6.43:1 (AA)** |
| Brand text link / active nav | `--brand-vermilion-text` | `#EB725C` | **5.47:1 (AA)** on surface, **5.92:1** on base |
| On-brand ink | `--ink-on-brand` | `#FFF7EA` | warm parchment white |
| Semantic OK (sage-jade) | `--status-ok` | `#62BE93` | **7.18:1 (AAA)** on surface |
| Semantic Warn (studio amber) | `--status-warn` | `#E5AA47` | **7.85:1 (AAA)** on surface |
| Semantic Info (film slate) | `--status-info` | `#7AB3D9` | **7.16:1 (AAA)** on surface |
| Semantic Error (alert crimson) | `--status-err` | `#F06A6A` | **5.38:1 (AA)** on surface |

> [!NOTE]
> Notice why `--brand-vermilion-solid` (`#C83A23`) differs slightly from the logo tile (`#D9432B`): `#EDE3CF` on `#D9432B` only hits **3.44:1**, which fails WCAG AA for button text. Using `#C83A23` + `#FFF7EA` preserves the exact vermilion hue while hitting **4.83:1**, and `--brand-vermilion` (`#D9432B`) stays verbatim on the logo mark, active left-rail bar, and borders.

**Typography & Surface Craft**
- **Type:** Clean sans body (`system-ui, "Cantarell", "DejaVu Sans", sans-serif` — or offline bundled `@fontsource` if approved in Open Questions), monospace strictly for CLI commands, run IDs, and hashes (`"Liberation Mono", "Adwaita Mono", ui-monospace, monospace`), `tabular-nums` on every spend, duration, and queue count.
- **No external CDNs / Google Fonts** — safe on private Tailscale / offline LAN.
- **No `backdrop-filter: blur()` glassmorphism soup** — flat matte layers separated by 1px warm borders and clean tonal steps.
- **One tactile printmaker moment:** the full distressed SVG logo stamp (`assets/.html`) rendered on the **Sign-In hero**, the **`/guide` banner**, and the empty-state studio stamp, paired with a lightweight 2.5% grain overlay *only* on those hero surfaces (never behind tables or dense forms).

**Pass 2 — Anti-Cliché Self-Critique (What We Deliberately Cut)**
- Replaced generic `A · B · C` middle-dot strings with spaced badges/columns.
- Removed all-caps section eyebrows (`STUDIO`, `PUBLISH`, `SYSTEM`) → calm sentence-case labels.
- Removed `→` arrows appended to button text → active verb labels (`Create Short`, `Open Guide`, `Lock Character`) with subtle icons.
- Avoided decorative card hover-bounce and scattered fade-in animations; motion is strictly response-driven (`transform`/`opacity` only, honoring `prefers-reduced-motion`).
- Split the 939-line `CinemaScreen.tsx` monolith and removed all inline `style={{…}}` hacks flagged across `CastingRoomPanel.tsx`, `TopicsScreen.tsx`, `SetupScreen.tsx`, `TraceDrawer.tsx`, `FarmerTimerPanel.tsx`, and `ConfirmDialog.tsx`.

---

## Layout & Navigation Architecture

```text
Desktop (>= 1024px)
+------------------------------------------------------------------------------+
| [≡] [ClawMark] ClawUpload   [ Search screens, topics, docs... ⌘K ]  [?] [Ch▾] [+ Create] | 56px
+-------------------+----------------------------------------------------------+
| Workspace         |                                                          |
|  ▪ Dashboard      |  Page Title + plain-English subtitle       [Primary CTA] |
|    Content        |                                                          |
|    Create         |  +----------------------------------------------------+  |
| Cinema            |  |  Contextual workspace content (max 1200px)         |  |
|    Cinema Studio  |  |  Cards, 9:16 / 16:9 previews, queues, chat, runs   |  |
| Operate           |  +----------------------------------------------------+  |
|    Health & Farm  |                                                          |
|    Setup          |                                                          |
|    Guide          |                                                          |
| Configure         |                                                          |
|    Settings       |                                                          |
|    Secrets        |                                                          |
|    Connection     |                                                          |
+-------------------+----------------------------------------------------------+
  240px (64px collapsed)

Phone (< 1024px)
+----------------------------------+
| [ClawMark] ClawUpload [Ch▾] [?]  | 56px sticky top bar
+----------------------------------+
| Scrollable screen content        |
| (44px tap targets, safe insets)  |
+----------------------------------+
| Home | Content | Create | Cinema | More | 60px + safe-area-inset-bottom
+----------------------------------+
```

**Preserved route & fitness-sensor invariants:**
- Every existing route stays alive (`/`, `/topics`, `/produce`, `/cinema`, `/settings`, `/more`, `/more/setup`, `/more/health`, `/more/config`, `/more/secrets`, plus redirects `/infra`, `/more/voice`, `/more/scheduler`, `/more/connection`).
- New route: **`/guide`** (in-app interactive handbook & workflow steps).
- `client/src/screens/InfraScreen.tsx`, `VoiceScreen.tsx`, `SchedulerScreen.tsx` remain untouched on disk to satisfy `harness/sensors/client_fitness.py` `REQUIRED`.
- `AppShell.tsx` preserves literal route references `/settings`, `/more/setup`, `/more/health`, and `More`, and does not use `NAV.slice(0, 5)` or `JSON.stringify` in `PRIMARY` screens.
- Auth invariant untouched: Bearer token strictly in `Authorization` header (never in URLs or WebSocket query strings).

---

## User Review Required

> [!IMPORTANT]
> **Governance doc alignment (`AGENTS.md` §4 & `CONTROL_PLANE_UI.md`):**
> `AGENTS.md` §4 currently mandates *"Pure blacks, ultra-deep blues, neon cyan accents, hot pink indicators, and glassmorphic panels."* Approving this plan replaces §4 and `harness/state/CONTROL_PLANE_UI.md` with the **ClawUpload Brand System** (`#1B1917` / `#EDE3CF` / `#D9432B`, matte tonal elevation, WCAG-verified tokens) and extends `harness/sensors/token_fitness.py` to enforce token compliance across `client/src/` CSS (while keeping `docs/architecture_viewer.html` passing).

> [!WARNING]
> **Uncommitted Plan 4 checkpoint:**
> Branch `colab-compute-hub` currently has 30 uncommitted files (Plan 4 `M9`/`M10`/`P10` + `requirements.txt` pins) on top of pushed commit `2ccea61`. Recommending we commit & push Plan 4 cleanly **first** before starting Wave 1 of the UI redesign, so backend + frontend changes stay cleanly reversible.

---

## Open Questions

1. **Checkpoint commit first?** Should I commit & push the uncommitted Plan 4 + `requirements.txt` changes to `colab-compute-hub` before touching `client/`? *(Recommended: yes.)*
2. **Icons package:** Install `lucide-react` (~10 kB gzipped, MIT) inside `client/` (matching `package-lock.json` via `npm install lucide-react`) for crisp monochrome studio icons, or hand-write inline SVGs? *(Recommended: `lucide-react`.)*
3. **Typography (offline-safe):** Keep zero-extra-package local system font stack (`system-ui` + `Liberation Mono`), OR bundle self-hosted `@fontsource` fonts (e.g., **Space Grotesk** for display headings + **IBM Plex Sans** for crisp UI + **IBM Plex Mono** for CLI/IDs — adds ~90 kB to `dist/`, still zero external CDN calls)? *(Recommended: `@fontsource/space-grotesk` + `@fontsource/ibm-plex-sans` for genuine printmaker studio personality, or system stack if you prefer smallest possible bundle.)*
4. **Scope of `docs/*.html`:** Leave `docs/architecture_viewer.html` on its existing palette for now (only restyling `client/` PWA), or align `docs/architecture_viewer.html` to `#1B1917` / `#EDE3CF` / `#D9432B` in a follow-up? *(Recommended: keep this plan tightly scoped to `client/` + governance + `token_fitness.py`.)*

---

## Proposed Changes

Changes are organized into **2 clean, verifiable waves** (each independently buildable and verified).

### Brand Assets & Governance (Wave 1)

#### [NEW] [clawupload-mark-full.svg](file:///home/sarakb/projects/clawupload/client/public/brand/clawupload-mark-full.svg)
Extract the exact full distressed stamp SVG from [assets/.html](file:///home/sarakb/projects/clawupload/assets/.html) (no `c2pa` metadata; keep `assets/.html` untouched). Used strictly at large sizes (Sign-In hero, `/guide` brand header, empty-state stamp).

#### [NEW] [ClawMark.tsx](file:///home/sarakb/projects/clawupload/client/src/components/ClawMark.tsx)
Lightweight (~1 KB), zero-filter inline `<svg viewBox="0 0 100 100">` derived from the exact claw cable, curved cream prongs, and tilted `-6°` `#D9432B` play-tile coordinates of `assets/.html`. Used in the 56px top bar, favicon, and mobile header so scrolling stays 60fps at every DPI. Optional gentle hover tilt on the play tile only (disabled under `prefers-reduced-motion`).

```tsx
// Excerpt: crisp geometric ClawMark paired with accessible typographic wordmark
export function ClawMark({ size = 28 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 100 100" aria-hidden="true" className="claw-mark">
      <rect width="100" height="100" rx="18" fill="var(--bg-base)" stroke="var(--border-strong)" strokeWidth="3" />
      <path d="M50 8V30" stroke="var(--ink-primary)" strokeWidth="6" strokeLinecap="round" />
      <path d="M37 26H63L61 38H39Z" fill="var(--ink-primary)" />
      <path
        d="M42 35C26 40 20 53 23 67C24 78 29 86 38 90M58 35C74 39 80 52 77 67C76 78 71 86 62 90"
        fill="none" stroke="var(--ink-primary)" strokeWidth="7.5" strokeLinecap="round"
      />
      <g className="claw-mark__tile" transform="rotate(-6 50 66)">
        <rect x="30" y="49" width="40" height="33" rx="6" fill="var(--brand-vermilion)" />
        <path d="M45 58L61 65.5L45 73Z" fill="var(--bg-base)" />
      </g>
    </svg>
  );
}
```

#### [NEW] [favicon.svg](file:///home/sarakb/projects/clawupload/client/public/favicon.svg)
Clean geometric ClawMark favicon matching the brand icon.

#### [MODIFY] [icon-192.png](file:///home/sarakb/projects/clawupload/client/public/icon-192.png) & [icon-512.png](file:///home/sarakb/projects/clawupload/client/public/icon-512.png)
Regenerate from the actual ClawUpload brand SVG via headless Chrome (`192×192`, `512×512`) so installed phone PWAs show the real arcade-claw icon instead of the old blue placeholder.

#### [MODIFY] [index.html](file:///home/sarakb/projects/clawupload/client/index.html) & [manifest.webmanifest](file:///home/sarakb/projects/clawupload/client/public/manifest.webmanifest)
Set `theme-color` and `background_color` to `#1B1917`, add `<link rel="icon" type="image/svg+xml" href="/app/favicon.svg" />`, and ensure `<html lang="en">` carries `color-scheme: dark`.

#### [MODIFY] [AGENTS.md](file:///home/sarakb/projects/clawupload/AGENTS.md) & [CONTROL_PLANE_UI.md](file:///home/sarakb/projects/clawupload/harness/state/CONTROL_PLANE_UI.md)
Update §4 to codify the **ClawUpload Studio Brand System** (`#1B1917` / `#EDE3CF` / `#D9432B`, WCAG AA/AAA tokens, flat matte elevation, no `backdrop-filter` blur soup, 4px grid, `prefers-reduced-motion`) and document the `/guide` screen + updated `Content & Queues` (`P10` Long + Curator) + 4-tab `Cinema Studio` contracts.

#### [MODIFY] [token_fitness.py](file:///home/sarakb/projects/clawupload/harness/sensors/token_fitness.py)
Extend scanning from `docs/` to also scan `client/src/**/*.css` (permitting `:root` custom property definitions in `tokens.css` only, blocking raw hex/rgb/rgba everywhere else in `client/src/`). Also flag `transition: all` in `client/src/**/*.css`.

---

### Design Tokens, Global Primitives & Shell (Wave 1)

#### [MODIFY] [tokens.css](file:///home/sarakb/projects/clawupload/client/src/styles/tokens.css)
Replace slate-blue glassmorphism tokens with the WCAG-verified warm-charcoal + parchment + vermilion token ladder (`--bg-canvas`, `--bg-base`, `--bg-surface`, `--bg-elevated`, `--ink-primary/secondary/tertiary`, `--brand-vermilion*`, `--status-ok/warn/info/err`, `--radius-sm/md/lg/pill`, `--space-1..7` strict 4px grid, `--topbar-height: 56px`, `--sidebar-width: 240px`, `--sidebar-collapsed: 64px`).

#### [MODIFY] [global.css](file:///home/sarakb/projects/clawupload/client/src/styles/global.css)
- Add `color-scheme: dark` on `html`, skip-to-content link (`.skip-link`), `scroll-margin-top`, `touch-action: manipulation`, explicit `background-color` + `color` on native `<select>`.
- Replace `backdrop-filter` panels with crisp matte `--bg-surface` cards, subtle `--border-subtle` dividers, and explicit property transitions (never `transition: all`).
- Add reusable layout utility classes (eliminating inline `style={{…}}` across all components): `.page-header`, `.card-grid`, `.aspect-9x16`, `.aspect-16x9`, `.chat-thread`, `.chat-bubble`, `.chat-bubble--user`, `.chat-bubble--assistant`, `.stepper`, `.portrait-card`, `.code-block`, `.empty-state`, `.badge--neutral`, `.badge--err`, `.search-palette`.
- Keep all 8 interaction states (Idle, Hover, Focus-visible, Active/Pressed, Loading, Success, Failure, Disabled) and `prefers-reduced-motion` safeguards.
- Subtle inline grain SVG data-URI applied strictly on `.brand-hero` (Sign-In + Guide hero card).

#### [MODIFY] [AppShell.tsx](file:///home/sarakb/projects/clawupload/client/src/components/AppShell.tsx) & [AppShell.css](file:///home/sarakb/projects/clawupload/client/src/components/AppShell.css)
- **56px sticky top bar:** sidebar collapse button (`aria-label`), `<ClawMark />` + `ClawUpload` link (Home), Quick Search trigger (`⌘K` / `/`), `?` Guide icon button, active channel avatar pill + dropdown (initial badge colored deterministically from brand tones + full channel name), vermilion solid `+ Create` dropdown (`New Short`, `New Long Video`, `New Movie Episode`, `Add Channel`).
- **240px collapsible left rail** (64px icon-only collapsed mode persisted in `localStorage`): Workspace (`Dashboard`, `Content`, `Create`), Cinema (`Cinema Studio`), Operate (`Health & Farmer`, `Setup`, `Guide`), Configure (`Settings`, `Secrets`, `Connection`). Active item displays 3px left vermilion bar (`#D9432B`) + subtle warm pill highlight.
- **Mobile (< 1024px):** clean 56px header + 5-tab bottom bar (`Home`, `Content`, `Create`, `Cinema`, `More`) with crisp icons, 44px touch targets, and `safe-area-inset-bottom`.

#### [NEW] [CommandSearchModal.tsx](file:///home/sarakb/projects/clawupload/client/src/components/CommandSearchModal.tsx)
Lightweight native `<dialog>` quick-jump palette triggered by `⌘K` / `Ctrl+K` / `/` or top-bar search button — filters screens, workflow Guide articles, and active channel actions with keyboard arrow navigation and `Esc` close.

#### [MODIFY] [App.tsx](file:///home/sarakb/projects/clawupload/client/src/App.tsx)
Add `<Route path="guide" element={<GuideScreen />} />` and verify all legacy redirects stay intact.

---

### Core Screens — Wave 1

#### [MODIFY] [SignInScreen.tsx](file:///home/sarakb/projects/clawupload/client/src/screens/SignInScreen.tsx)
Split-feel centered studio card showcasing the **full distressed ClawUpload stamp SVG** (`/app/brand/clawupload-mark-full.svg`) over subtle grain, clear password input (`autoComplete="current-password"`, `spellCheck={false}`), inline error handling with actionable fix text, and same-origin URL hiding preserved.

#### [MODIFY] [StatusScreen.tsx](file:///home/sarakb/projects/clawupload/client/src/screens/StatusScreen.tsx)
Redesign as **Studio Dashboard**:
1. **Onboarding Stepper** (collapses automatically once `ready_to_produce` is true): live 4 steps pulled from `api.setup(active)` — *Connect Keys*, *Connect YouTube*, *Pick Voice & Music*, *Launch First Video* — each linking directly to the right screen.
2. **3 Quick-Create Format Cards** with crisp tactile aspect silhouettes (`9:16 Short`, `16:9 Long Video`, `16:9 / 9:16 Cinema Episode`) routing into `/produce` or `/cinema`.
3. **Readiness & Compute Strip** showing OpenRouter, YouTube OAuth, Uploads live/paused, Farmer status, Colab Compute Hub online/offline failover mode, and Redis — zero raw JSON, `tabular-nums` stats.
4. **Recent Runs feed** with visual pipeline badges, status pills, relative timestamps via `Intl.RelativeTimeFormat`, and one-click **Trace** button opening the restyled `TraceDrawer`.

#### [NEW] [GuideScreen.tsx](file:///home/sarakb/projects/clawupload/client/src/screens/GuideScreen.tsx)
Interactive in-app **`/guide` Studio Handbook** (sidebar **Guide** + top-bar `?` + **More**):
- **Brand banner** featuring `/app/brand/clawupload-mark-full.svg`, plain-English overview of how the 3 verticals differ (*Shorts = fast vertical, deterministic; Long = educational 16:9 + AI topic curator, deterministic; Cinema = episodic AI universes, canon continuity, lip-sync & human approval gates*).
- **Live Setup Status bar** pulled from `api.setup(active)` and `api.computeHubStatus()` showing green/amber status dots beside each chapter.
- **Filterable / searchable step-by-step cards** with copy-to-clipboard `./run.sh` commands (`navigator.clipboard` + toast feedback + `aria-label`):
  1. First-Time Channel Setup (isolated folder, OAuth, OpenRouter, `env.json`)
  2. Producing Shorts (topic queue vs one-off, playlist routing, Farmer timer)
  3. Educational Long Videos & AI Topic Curator (`P10` queue workflow)
  4. Cinema Universes, Casting Room & Character Model Approval (`M10` two-way casting & plot mandates)
  5. Free Colab `T4` vs OpenRouter Failover (`rclone`, Drive mailbox, `STOP` switch, `Qwen3-TTS`)
  6. Running a 90s Pilot & Hard Spend Cap (`movie_pilot_90s`, `$20` cap, `I2VRejectedError`)
  7. Inspecting Traces, Logs & Troubleshooting (`events.jsonl`, root-owned folder `chown` fix, 401 Bearer check)
- Direct deep-link buttons on each card straight to `/more/secrets`, `/topics`, `/produce`, `/cinema`, `/more/config`, `/more/health`.

#### [MODIFY] [SetupScreen.tsx](file:///home/sarakb/projects/clawupload/client/src/screens/SetupScreen.tsx), [SecretsScreen.tsx](file:///home/sarakb/projects/clawupload/client/src/screens/SecretsScreen.tsx), [HealthScreen.tsx](file:///home/sarakb/projects/clawupload/client/src/screens/HealthScreen.tsx), [MoreScreen.tsx](file:///home/sarakb/projects/clawupload/client/src/screens/MoreScreen.tsx), [SettingsScreen.tsx](file:///home/sarakb/projects/clawupload/client/src/screens/SettingsScreen.tsx)
- Migrate to new matte warm-charcoal components, icons, inline-style-free CSS classes, and step-card visual hierarchy (4-step numbered sequence on `SecretsScreen`, clear status cards + `chown` copy button on `HealthScreen` Colab Compute Hub panel, prominent `Guide` card on `MoreScreen`).

---

### Feature-Complete Studio Screens — Wave 2

#### [MODIFY] [client.ts](file:///home/sarakb/projects/clawupload/client/src/api/client.ts)
Add typed client methods for the 3 already-live `P10` backend routes in [main.py](file:///home/sarakb/projects/clawupload/app/control_api/main.py#L1027-L1055):
- `listLongTopics(niche: string)` → `GET /v1/topics/long?niche=…`
- `addLongTopic(niche: string, topicText: string)` → `POST /v1/topics/long`
- `curateLongTopics(niche: string, count?: number, durationMinutes?: number)` → `POST /v1/topics/long/curate`

#### [MODIFY] [TopicsScreen.tsx](file:///home/sarakb/projects/clawupload/client/src/screens/TopicsScreen.tsx)
Upgrade into **Content & Queues** with URL-synced `?tab=shorts|long|curator` state:
- **Shorts Queue:** existing search, add, bulk paste, inline edit, confirm delete, unmark — restyled cleanly without inline styles, clear empty-state guidance.
- **Long Queue (`P10`):** niche selector (`api.catalogNiches()`), add educational topic, view pending & processed lists.
- **AI Topic Curator (`P10`):** niche picker, idea count (`3–15`), target minutes, **Draft Ideas** button calling `curateLongTopics`, preview added ideas with direct link to launch in `/produce?pipeline=long`.

#### [MODIFY] [ProduceScreen.tsx](file:///home/sarakb/projects/clawupload/client/src/screens/ProduceScreen.tsx)
Two-column **Create** studio wizard (collapses to 1 column on phone):
- **Left column:** visual format selector cards (`9:16 Short` vs `16:9 Long-form`), niche/playlist picker, queue vs custom topic toggle, script override, scene & image counts with visual **Media Mix Bar** showing stills vs motion ratio, music toggle & track dropdown.
- **Right sticky preview card:** live `Channel → YouTube Playlist` route card, checklist of exact plain-English blockers if Launch is disabled (with fix links), live run stage stepper when executing, and one-click **Inspect Trace** drawer button.
- Support query params (`?pipeline=shorts|long`) so `+ Create` dropdown and Dashboard quick-cards deep-link directly.

#### [MODIFY] [CinemaScreen.tsx](file:///home/sarakb/projects/clawupload/client/src/screens/CinemaScreen.tsx) & [CastingRoomPanel.tsx](file:///home/sarakb/projects/clawupload/client/src/components/CastingRoomPanel.tsx)
Refactor into **4 crisp URL-synced sub-tabs** (`?tab=cast|room|launch|runs`) and extract cohesive sub-components if `CinemaScreen.tsx` stays > 450 lines:
1. **Cast & Models:** universe picker/creator + large **Character Portrait Approval Cards** (`aspect-ratio: 3/4` Bearer-loaded previews, status badge, role/authority/pinned badges, Approve / Reject / Pin / Canon Pack / Voice Seed buttons) + **Location Plates** grid + Series arcs.
2. **Casting & Story Room:** clean **left/right chat bubbles** (Your messages vs Casting Director), inline structured **Proposal Lock Cards** with one-click *Lock & Inject*, auto-cast policy selector, opt-in canon generation switch, **Plot Mandates** inject list, and collapsible **Casting Ledger**. Zero inline style soup!
3. **Launch Episode:** two-column wizard — premise, episode plot inject prompt, multi-character cast & outfit picker, format cards (`16:9 Movie`, `9:16 Vertical`, `90s Pilot` highlighted as recommended first live test), `hybrid` vs `all_video` selector, duration slider, live **Estimated Cost & `$20` Cap Meter**, and `review_only` toggle.
4. **Runs & Approvals:** visual stage-gate stepper (`Story → CanonRefs → Board → Picture → Render`), spend summary + `lipsync_pending` & `voice_timbre_warning` callouts, screenplay & shot-list viewer, Approve / Reject / Resume actions, and **Trace** button.

#### [MODIFY] [ConfigScreen.tsx](file:///home/sarakb/projects/clawupload/client/src/screens/ConfigScreen.tsx)
Add live **search box** + **category tabs** (*General*, *Voice & Music*, *Compute Hub*, *Cinema & Budget*, *Playlists*), human-readable helper text (no raw dotted key leaks), dirty-change count on the sticky **Save / Revert** bar, and keep `PlaylistEditorPanel` + Reset defaults `<dialog>`.

#### [MODIFY] [TraceDrawer.tsx](file:///home/sarakb/projects/clawupload/client/src/components/TraceDrawer.tsx), [ConfirmDialog.tsx](file:///home/sarakb/projects/clawupload/client/src/components/ConfirmDialog.tsx), [FarmerTimerPanel.tsx](file:///home/sarakb/projects/clawupload/client/src/components/FarmerTimerPanel.tsx), [NewChannelSetupPanel.tsx](file:///home/sarakb/projects/clawupload/client/src/components/NewChannelSetupPanel.tsx), [PlaylistEditorPanel.tsx](file:///home/sarakb/projects/clawupload/client/src/components/PlaylistEditorPanel.tsx), [YoutubeConnectPanel.tsx](file:///home/sarakb/projects/clawupload/client/src/components/YoutubeConnectPanel.tsx)
Remove inline `style={{…}}`, standardize button labels & icons, ensure `overscroll-behavior: contain` on dialogs/drawers, and add `aria-live="polite"` / `aria-label` compliance per `web-design-guidelines`.

---

## Verification Plan

### Automated Tests & Sensors
1. **TypeScript + Vite production build:**
   ```bash
   cd client && npm run build
   ```
2. **Three-layer repo verification gate** (Ruff, MyPy, `tsc --noEmit`, all 8 sensors including updated `token_fitness.py` scanning `client/src/` + `client_fitness.py`, full pytest suite, CLI smoke):
   ```bash
   bash harness/verify.sh
   ```
3. **Zero raw-color / anti-pattern grep check on `client/src/`:**
   Confirm zero hex/rgb/rgba outside `tokens.css`, zero `transition: all`, zero `outline: none` without `:focus-visible`, zero `JSON.stringify` in primary views.
4. **Web Interface Guidelines audit** (`web-design-guidelines` skill): check modified `.tsx`/`.css` files for missing `aria-label`, form labels, `prefers-reduced-motion`, image dimensions, `tabular-nums`, keyboard handlers, and `…` typography.

### Visual & Interactive Verification (Headless Chrome)
Launch built `client/dist` locally via `PYTHONPATH=app python -m control_api.main` (or Vite preview + mocked API fixture strictly in scratch dir if no live token configured), capture and **visually inspect** screenshots via `read_file`:
- **Desktop (`1440×900`):** Sign-In (full distressed SVG stamp), Dashboard, `/guide`, Content & Queues (`P10` Long + Curator), Create wizard, Cinema Studio (all 4 sub-tabs), Settings, Health & Farmer.
- **Phone (`390×844`):** Sign-In, Dashboard, bottom nav alignment + safe-area spacing, Create wizard, Casting Room chat bubbles, Portrait Approval cards.
- Verify **zero console errors**, crisp `<ClawMark />` and regenerated `icon-192.png`/`icon-512.png`, WCAG legibility, zero horizontal overflow on 390px, and smooth keyboard navigation (`Tab`, `⌘K`, `Esc`).
- Clean up any temporary scratch files and confirm `git status` contains only intended edits.

### Manual Verification (Your Side After Merge)
- Open the Control API URL on your phone over Tailscale and add to Home Screen to verify the new ClawUpload arcade-claw PWA icon and `#1B1917` splash background.
- Click through `/guide` and verify the copy buttons and live readiness dots match your real channel setup.
