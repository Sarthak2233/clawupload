# Implementation Plan: Modern Scroll-Driven ClawUpload Landing Page at `/`

## Goal Description

Replace the current unauthenticated sign-in redirect/SPA dump at **`http://0.0.0.0:8080/`** with a distinctive, cinema-grade **ClawUpload Landing Page** featuring:
- **Scroll-driven animations** (native CSS `scroll()`, `view()`, `view-timeline`, `animation-range: entry` with `IntersectionObserver` / `scroll` fallbacks — 60fps compositor-only `transform` / `opacity` / `clip-path`).
- **Mouse-reactive interactions** (pointer-driven **arcade-claw parallax sway**, warm vermilion **cursor spotlight hairline** on showcase panels, and crisp tactile hover/press states — desktop fine-pointer only).
- **Zero external CDNs or extra npm bloat**, using ClawUpload's already-installed self-hosted fonts (`Space Grotesk`, `IBM Plex Sans`, `IBM Plex Mono`) and strict `client/src/styles/tokens.css` design tokens.
- **Unchanged `/app/*` PWA**: `/app`, `/app/`, and `/app/{full_path:path}` continue serving the authenticated Studio Control Plane identically.
- **Honest, secret-free content**: zero fake metrics or fake testimonials, zero exposed channel names/keys/runs on unauthenticated `/` (only pings public `GET /v1/health` → `{"status": "ok"}`).

---

## Skills Discovered (`/find-skills`) & Already Loaded

### Already Active & Retrieved
- **`frontend-design`** — brand-grounded visual identity, anti-template restraint, two-pass design check.
- **`modern-web-guidance`** — retrieved `parallax-scroll-effects`, `scroll-progress-indicator`, `scroll-entry-exit-effects`, and `motion` guides (strict `@supports ((animation-timeline: view()) and (animation-range: entry))`, `prefers-reduced-motion` opt-in, `WCAG 2.2.2` pause button, compositor-only properties).
- **`web-design-guidelines`** — accessibility, contrast, semantic HTML, focus states.

### Verified Optional Skills from `skills.sh` (via `pnpm dlx skills find`)
| Skill | Installs | Why it fits | Install Command |
|---|---:|---|---|
| **`pbakaus/impeccable@impeccable`** | `522.3K` | High-craft visual design polish & anti-slop critique | `pnpm dlx skills add pbakaus/impeccable@impeccable -g -y` |
| **`wshobson/agents@brand-landingpage`** | `40.7K` | Brand-led landing page pacing, hierarchy & CTAs | `pnpm dlx skills add wshobson/agents@brand-landingpage -g -y` |
| **`github/awesome-copilot@gsap-framer-scroll-animation`** | `4.5K` | Official GitHub scroll-animation patterns (if you later opt into GSAP/Framer) | `pnpm dlx skills add github/awesome-copilot@gsap-framer-scroll-animation -g -y` |
| **`mengto/skills@cinematic-scroll-storytelling`** | `4.5K` | Scroll-driven narrative section choreography | `pnpm dlx skills add mengto/skills@cinematic-scroll-storytelling -g -y` |

> None have been installed yet (planning mode). Tell me if you want any installed globally before I build — otherwise I will execute directly with our already-active `frontend-design` + `modern-web-guidance` + `web-design-guidelines` stack.

---

## Two-Pass Visual & Motion Design Plan (`frontend-design`)

### Pass 1: Brand-Grounded System & Wireframe
- **Palette (exclusively from `client/src/styles/tokens.css` — zero raw hex anywhere else):**
  - Espresso darkroom canvas `--bg-canvas` (`#141210`) & stage base `--bg-base` (`#1b1917`)
  - Elevated matte surfaces `--bg-surface` (`#23201d`) & `--bg-elevated` (`#2c2824`)
  - Parchment ink `--ink-primary` (`#ede3cf`) & secondary `--ink-secondary` (`#b5a996`)
  - Vermilion signal `--brand-vermilion` (`#d9432b`), AA button `--brand-vermilion-solid` (`#c83a23` + `#fff7ea`), links `--brand-vermilion-text` (`#eb725c`)
- **Typography:** `Space Grotesk` (tight `-0.03em` display headlines), `IBM Plex Sans` (readable `< 68ch` body copy), `IBM Plex Mono` (`tabular-nums` for real benchmark rates, GPU timing, and CLI snippets).
- **Layout & Scroll Rhythm:**

```text
[ Scroll progress hairline (vermilion, scaleX driven by scroll()) ]
[ Sticky shrinking header: ClawMark · ClawUpload | Studio | Workflows | Motion: On/Pause | Open Studio ]

1. HERO (100svh, darkroom grain stage + pointer parallax)
   Left:  "One claw. Three formats. Zero idle GPU spend."
          Plain-language lead + [Open Studio] [Live Workflows] + live /v1/health dot
   Right: Oversized arcade-claw gantry SVG lifting a tilted vermilion play tile
          (subtle pointer sway + scroll-parallax depth separation across 3 layers)

2. THREE VERTICALS (asymmetric editorial frames with scroll entry reveals + cursor spotlight)
   [ 9:16 Shorts ]   [ 16:9 Long-Form ]   [ 24p Cinema Episodes ]
   Deterministic     Deterministic + P10  LangGraph dual-thread + DoP + MuseTalk
   -> /app/produce   -> /app/produce      -> /app/cinema

3. SCROLLYTELLING: HOW A MOVIE RUNS AT $0/HR IDLE (sticky visual rail + 4 scroll chapters)
   Ch 1: Story & Casting (CPU · $0/hr)   — CinemaCrewGraph (6 nodes) + Gate A interrupt
   Ch 2: Ephemeral Spot Batch            — RunPod 4090/5090 + R2, volumeInGb=0, trap EXIT
   Ch 3: Director Critic & $0 Patching   — CinemaReviewLoop, edit_notes, dirty_shots only
   Ch 4: Isolated Upload & Audit         — output/channels/<CH>/ (0600), events.jsonl

4. INTERACTIVE COMPUTE & COST SWITCHER (client-side only, zero API calls)
   [ budget_batch_runpod ]  [ free_colab ]  [ api_only_openrouter ]
   Shows real 8-task routing table + honest 11-min Cinema cost benchmark from profiles.yaml

5. HARD INVARIANTS BENTO (asymmetric grid, spotlight border)
   9 Fitness Sensors · Triple Auto-Kill Dead-Man Switch · volumeInGb: 0
   SecretInMailboxError · Vertical-Local Catalog Reuse · Read-Only cinema_graph.db

6. FOOTER CTA & QUICK LAUNCH
   ClawMark stamp · "Launch the studio." · [Open Studio] [Workflows] [12 Diagrams] [Guide]
   Copyable: PYTHONPATH=app python -m control_api.main
```

### Pass 2: Review & Anti-Slop Revisions
- **Cut generic SaaS clichés:** No fake user avatars, no invented "10x faster" marketing claims, no identical rounded-card grid, no ALL-CAPS eyebrow labels above every heading, no middle-dot metadata soup, no `→` glyphs baked into buttons.
- **One memorable focal moment:** The hero **arcade-claw stage** lifting the vermilion play tile with layered pointer parallax + scroll-linked lift, paired with the **sticky 4-act Cinema scrollytelling rail** below.
- **Motion & A11y safety (WCAG 2.2.2 / 2.3.1):**
  - Default-static resting states (`opacity: 1` if animations are disabled or unsupported — nothing stays invisible!).
  - Opt-in motion gated inside `@media (prefers-reduced-motion: no-preference)`.
  - Visible **"Pause motion" / "Play motion"** button in the header (`aria-pressed` omitted when label swaps, per `modern-web-guidance`!).
  - Pointer spotlight/parallax strictly gated behind `@media (hover: hover) and (pointer: fine)` and disabled when paused.

---

## User Review Required

> [!IMPORTANT]
> **Root route change (`GET /`):** Today `GET /` serves the React PWA sign-in shell. With this plan, `GET /` serves the new public **Landing Page** (`client/dist/landing.html`), and every **Open Studio** button links straight to `/app/` (plus `/app/workflows`, `/app/produce`, `/app/cinema`, `/app/guide`). Existing bookmarks to `/app/*` stay 100% unchanged.

> [!NOTE]
> **Zero new npm dependencies vs GSAP/Framer Motion:** This plan uses **native CSS Scroll-Driven Animations + ~90 lines of TypeScript (`requestAnimationFrame` lerp + `IntersectionObserver` fallback)** so the landing page adds **0 KB** of third-party runtime dependencies, passes offline-only requirements, and hits 60fps compositor performance.

## Open Questions

> [!NOTE]
> 1. **Should `/` show the Landing Page every time, or auto-skip straight to `/app/` if a user already has a saved bearer token?** (Recommended: keep `/` always showing the landing page with a subtle `"Continue to Studio"` label if a token exists in `localStorage` — never auto-redirecting away from a URL the user intentionally visits.)
> 2. **Optional skills:** Do you want me to install `pbakaus/impeccable@impeccable` and/or `wshobson/agents@brand-landingpage` globally via `pnpm dlx skills add` before building, or proceed directly with the already-loaded `frontend-design` + `modern-web-guidance`?
> 3. **Animation engine:** Confirm staying dependency-free (native CSS Scroll-Driven Animations + vanilla pointer parallax TS) rather than adding `gsap` / `framer-motion` to `client/package.json`.

---

## Proposed Changes

### 1. Vite Multi-Page Entry (`client/`)

#### [MODIFY] [vite.config.ts](file:///home/sarakb/projects/clawupload/client/vite.config.ts)
- Add `build.rollupOptions.input` with both `app: "index.html"` and `landing: "landing.html"` so both bundles share hashed self-hosted `@fontsource/*` WOFF2 files under `/app/assets/` with zero duplication and zero CDN calls.

#### [NEW] [landing.html](file:///home/sarakb/projects/clawupload/client/landing.html)
- Clean HTML5 entry (`color-scheme: dark`, `theme-color: #1B1917`, favicon, semantic title/description, loads `/src/landing/main.ts`).

#### [NEW] [landing.css](file:///home/sarakb/projects/clawupload/client/src/landing/landing.css)
- Imports `../styles/tokens.css` first; **zero raw hex/rgb/rgba**, **zero `transition: all`**, strictly compliant with `harness/sensors/token_fitness.py`!
- Scroll progress hairline (`animation-timeline: scroll()`), shrinking sticky header, hero 3-layer parallax (`view-timeline` + `translateY`), scroll entry reveals (`view()` + `animation-range: entry`), pointer spotlight mask (`--sx`, `--sy` updated via compositor-friendly pseudo-element `opacity`/`background`), sticky 4-act scrollytelling layout, asymmetric verticals & invariants grid, responsive down to `320px` mobile.
- Full `@supports ((animation-timeline: view()) and (animation-range: entry))` + `@media (prefers-reduced-motion: no-preference)` + `[data-motion="paused"]` handling.

#### [NEW] [main.ts](file:///home/sarakb/projects/clawupload/client/src/landing/main.ts)
- Lightweight TypeScript controller (< 140 lines):
  1. **Hero & spotlight mouse controller:** `requestAnimationFrame`-throttled lerp updating `--mx`/`--my` on the arcade-claw hero stage and `--sx`/`--sy` on spotlight cards (only when `hover: hover`, `pointer: fine`, motion not reduced, and not paused).
  2. **Scroll-animation fallback:** `IntersectionObserver` + passive scroll listener ONLY when `!CSS.supports("(animation-timeline: view()) and (animation-range: entry)")` and motion is allowed (matching `modern-web-guidance`).
  3. **Scrollytelling active chapter sync:** Highlights the current chapter in the sticky Cinema lifecycle diagram as you scroll past chapters 1–4.
  4. **Interactive compute preset switcher:** Pure client-side toggle updating the 8-task routing table and honest 11-min Cinema estimate (`budget_batch_runpod`, `free_colab`, `api_only_openrouter`).
  5. **Motion pause/play toggle** (persisted in `sessionStorage`), **copyable CLI snippet button**, **public `/v1/health` status check** (fail-silent if offline), and subtle `"Continue to Studio"` CTA upgrade when a local bearer key exists.

---

### 2. Backend Root Route & Guard (`app/control_api/`)

#### [MODIFY] [main.py](file:///home/sarakb/projects/clawupload/app/control_api/main.py)
- Split `@app.get("/")` from `client_spa` into a dedicated `landing_page()` route serving `_CLIENT_DIST / "landing.html"` (falling back to `_CLIENT_DIST / "index.html"` if `landing.html` is absent).
- Keep `@app.get("/app")`, `@app.get("/app/")`, and `@app.get("/app/{full_path:path}")` serving the React PWA identically.
- Add `Cache-Control: no-cache` on `landing.html` so updates show immediately without stale browser caching.

---

### 3. Tests & Documentation

#### [NEW] [test_landing_page.py](file:///home/sarakb/projects/clawupload/tests/test_control_api/test_landing_page.py)
- Verifies:
  - `GET /` returns `200` without authentication when `landing.html` exists (and falls back cleanly to `index.html`).
  - `GET /` contains no secrets, channel names, or bearer tokens.
  - `GET /app/` continues serving `index.html` unchanged.
  - `GET /v1/health` stays `{"status": "ok"}`.

---

## Verification Plan

### Automated Verification
```bash
npm --prefix client run build
bash harness/verify.sh
```
Verifies Vite multi-page output (`client/dist/landing.html` + `client/dist/index.html` + shared self-hosted WOFF2 fonts), TypeScript clean, Ruff clean, MyPy clean, all **9** fitness sensors (`token_fitness.py` scanning `client/src/landing/landing.css`, `client_fitness.py`, etc.), full PyTest suite (including new `test_landing_page.py`), and Layer 3 CLI smoke checks.

### Visual & Interactive Verification
- Capture headless Google Chrome screenshots of `http://127.0.0.1:8080/` at:
  - Desktop hero (`1440×900`)
  - Mid-scroll scrollytelling & compute switcher (`1440×900`)
  - Mobile (`390×844`) verifying zero horizontal overflow and clean CTA tap targets
  - Verify `prefers-reduced-motion: reduce` leaves every section fully visible at `opacity: 1`.
