# ClawUpload product lens

Single source for **why** ClawUpload exists as an AI-native studio—not only a video generator.

**Related:** [`harness/state/phases.json`](../harness/state/phases.json) (phase truth), [`STUDIO_CAPABILITY_MATRIX.md`](STUDIO_CAPABILITY_MATRIX.md) (what ships today), [`harness/state/PRODUCTION_HARNESS.md`](../harness/state/PRODUCTION_HARNESS.md) (inner pipeline design).

## One instruction, full production

| Layer | Responsibility |
|-------|----------------|
| **User** | One natural-language creative intention (genre, mood, duration, aesthetic). No shot lists, codecs, or vendor tool IDs. |
| **Inner harness** | Creative direction → screenplay → storyboard → cinematography → continuity → scene production → sound → edit/grade. Uses specialized prompt roles, **model routing**, production rules, **sensors**, inferential reviewers, and **bounded repair** loops. |
| **Output** | Assembled film evaluated against format targets (frontier-class **per-clip** quality when production backends are enabled). |
| **Human** | Named checkpoints; revisions via **natural language** (e.g. “scene 12 moodier, slower dolly in”). |

**Invariant:** One-shot production is a **UX promise**, not an internal constraint. Externally: one brief → one deliverable. Internally: many stages, models, and retries—orchestrated invisibly.

## Output standard vs differentiation

### Parity (what viewers expect from 2025–2026 platforms)

- Short **async** clips (roughly 2–10s) tiled into longer episodes.
- Keyframe / still → image-to-video animation.
- Cinematic language (lens, movement, lighting) in generation prompts—not in user CLI flags.
- Character / style consistency via reference assets and reuse.

### Differentiation (why ClawUpload)

1. **Studio OS** — Shorts, long-form, and **universe cinema** on one stack (Docker, catalog, BYOK, Tailscale control plane).
2. **Canon** — Serialized episodes, continuity gate, **cinema-only** catalog reuse (`product_invariants.cinema_reuse`).
3. **Economics** — Shot-hash reuse, review-only planning runs, publish vertical reuse for Shorts/Long.
4. **Harness intelligence** — Filmmaking rules, runtime `qc_report.json`, repair policy—not a single vendor endpoint.
5. **Prompt checkpoints** — Story / Board / Picture / Sound / Cut in `production_manifest.json`.

## Dual vertical excellence

| Vertical | North star | Anti-pattern |
|----------|------------|--------------|
| **Publish** (Shorts/Long) | Hook craft, retention pacing, cost-aware **publish** reuse | Copying viral trend logic into serialized cinema |
| **Cinema** (Movie/Universe) | Watchable screen time + **canon-first** arcs | One-off trend topics that break universe bible |

Episode targets live in `phases.json` → `product_invariants.episode_standards`:

- **`movie_16x9`:** default **660s** (10–12 minute episodic band).
- **`movie_9x16`:** default **210s** vertical **chapters** (schema max 300s).

## Stub vs production cinema

| Mode | When | Output |
|------|------|--------|
| **Stub** | `CLAWUPLOAD_CINEMA_VISUAL_BACKEND=placeholder` (default) or missing API keys | Planning JSON + placeholder stills + composer MP4 |
| **Production** | `openrouter` or optional local `comfyui` (`full`) with env set | Real stills/clips via `studio_media` + catalog ingest |

Operator recipes: [OPERATIONS_MANUAL.md §15](OPERATIONS_MANUAL.md).

## Control plane UI (locked)

| Item | Choice |
|------|--------|
| Client | Single PWA in **`client/`** — Vite + React + TypeScript |
| Devices | Desktop browser + mobile browser on the same Tailnet; optional Add to Home Screen |
| Transport | Control API over Tailscale (bearer + MagicDNS base URL) |
| Screens | Studio remote IA in [`harness/state/CONTROL_PLANE_UI.md`](../harness/state/CONTROL_PLANE_UI.md): Home, Topics, Produce, Cinema, More (Setup/Health/Config/Secrets/Connection; legacy Infra/Voice/Scheduler redirect to Health) |

SwiftUI-only or separate desktop Electron apps are out of scope; Python pipelines stay API-only.

## Visual continuity modes

| Mode | Backend | Operator expectation |
|------|---------|----------------------|
| `off` | Placeholder | Planning + stub visuals |
| `lite` (default) | OpenRouter | Refs from universe YAML when present; pairing warnings via capabilities API |
| `full` | ComfyUI on Tailscale | Requires `COMFYUI_BASE_URL` + workflow JSON; blocks render when offline unless downgrade allowed |

Script approval defaults **on** (`CLAWUPLOAD_REQUIRE_SCRIPT_APPROVAL`); pairing policy `warn_and_block_render` per `phases.json` → `product_invariants.visual_continuity`.

## Agent vs runtime intelligence

| Layer | Location | Audience |
|-------|----------|----------|
| **Agent playbooks** | `.cursor/skills/`, `.agents/skills/right-interaction` | How engineers operate this repo (TDD, verify, harness) |
| **Runtime prompts** | `app/configs/prompts.yaml` | Pipeline LLMs at generation time |
| **Routing** | `harness/state/AGENT_ROUTING.md` | What to read first; custom studio—no third-party skill catalog |

Do not install marketplace skill packs into `app/` or treat external products (Sora-style autopilot, viral packs) as dependencies. Behavior is defined in harness code, `phases.json`, and operator docs.