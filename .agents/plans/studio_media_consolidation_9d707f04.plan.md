---
name: Studio media consolidation
overview: Reduce vertical confusion by documenting one architecture map, removing dead third-party cinema adapters (Runway/Veo), and consolidating OpenRouter (+ optional ComfyUI) visual generation into a single `services/studio_media` spine that cinema harness and docs reference—without rewriting Shorts/Long pipeline control flow or adding new fitness sensors.
todos:
  - id: arch-doc
    content: Add docs/ARCHITECTURE.md + link from AGENTS, AGENT_ROUTING, README; scrub Runway/Veo from operator docs
    status: completed
  - id: remove-stubs
    content: Delete runway/veo adapters; simplify model_router branches to openrouter|comfyui|placeholder
    status: completed
  - id: studio-media-pkg
    content: Create services/studio_media (protocol, openrouter, placeholder, comfyui, router); move comfyui_client if clean
    status: completed
  - id: rewire-cinema
    content: ProductionDirector + movie_assembler imports; deprecate production_harness/adapters and visual_backend duplicates
    status: completed
  - id: phases-vce-docs
    content: Align phases.json visual_continuity and PRODUCTION_HARNESS model table to OpenRouter+ComfyUI only
    status: completed
  - id: tests-verify
    content: Relocate router tests; pytest + harness/verify.sh green
    status: completed
isProject: false
---

# Clean structure: shared OpenRouter spine + clear vertical map

## Diagnosis (why it feels confusing)

```mermaid
flowchart TB
  subgraph publish [Publish Shorts/Long]
    SP[shorts_pipeline]
    LP[long_video_pipeline]
    SB[scene_builder]
    IG[image_generator]
    OVG[openrouter_video_generator]
    SP --> SB
    LP --> SB
    SB --> IG
    SB --> OVG
  end
  subgraph cinema [Cinema Movie]
    MP[movie_pipeline]
    PD[ProductionDirector]
    MR[ModelRouter]
    AD[adapters openrouter runway veo placeholder]
    VB[visual_backend wrappers]
    MP --> PD --> MR --> AD
    VB --> AD
    AD --> IG
    AD --> OVG
  end
```

| Pain | Where |
|------|--------|
| **Two paths to the same OpenRouter calls** | Publish: `scene_builder` → [`image_generator`](app/services/media/image_generator.py) / [`openrouter_video_generator`](app/services/video/openrouter_video_generator.py). Cinema: `ModelRouter` → [`adapters/openrouter_backend`](app/services/production_harness/adapters/openrouter_backend.py) → same modules. |
| **Dead vendor branches** | [`runway_backend.py`](app/services/production_harness/adapters/runway_backend.py), [`veo_backend.py`](app/services/production_harness/adapters/veo_backend.py) — stubs only; confuse “what we use”. |
| **Duplicate wrappers** | [`OpenRouterCinemaBackend`](app/services/production_harness/adapters/openrouter_backend.py) vs [`OpenRouterVisualBackend`](app/services/cinema/visual_backend.py) delegating to the former. |
| **Harness owns media** | Adapters live under `production_harness/` though they are **shared studio capabilities**, not director/QC logic. |
| **Protocol vs reality** | [`VisualBackend`](app/services/cinema/visual_backend.py) Protocol omits `output_path`; implementations use extended signatures (assembler uses `hasattr` + kwargs). |
| **Docs sprawl** | No single “start here” architecture; `PRODUCT_LENS`, `PRODUCTION_HARNESS`, `STUDIO_CAPABILITY_MATRIX` repeat overlapping backend lists. |

**Invariant (your choice):** Cinema production visuals = **OpenRouter** (lite/default) + **placeholder** (dev/offline) + **optional ComfyUI** (local `full` on Tailscale). **No Runway/Veo.** Publish vertical stays on existing generators (AGENTS zero-touch); it **shares** the same OpenRouter implementation via the new spine, not a second copy in harness adapters.

---

## Target structure

```mermaid
flowchart TB
  subgraph spine [services/studio_media]
    Proto[VisualBackend protocol]
    OR[openrouter_backend]
    PH[placeholder_backend]
    CF[comfyui_backend]
    RTR[resolve_backend env + VCE plan]
  end
  subgraph publish [Publish unchanged flow]
    SB[scene_builder]
    IG[image_generator delegates or calls spine]
  end
  subgraph cinema [Cinema]
    PD[ProductionDirector]
    PD --> RTR
    RTR --> OR
    RTR --> PH
    RTR --> CF
  end
  OR --> IG
  OR --> OVG[openrouter_video_generator]
```

| Layer | Responsibility |
|-------|------------------|
| **`services/studio_media/`** | Single place for **still/clip generation contracts** + OpenRouter, placeholder, ComfyUI backends + `resolve_visual_backend(name)`. |
| **`services/production_harness/`** | Director, approvals, VCE resolver, QC — **imports** `studio_media`, does not own vendor adapters. |
| **`services/cinema/`** | Beat/shot/continuity/assembler — **inject** `VisualBackend` from `studio_media` (thin re-export optional for backward compat). |
| **`services/media/` + `services/video/`** | Publish implementations; **optional thin delegation** to `studio_media` for stills/clips where safe (no scene_builder rewrite). |
| **`docs/ARCHITECTURE.md`** | One-page vertical map, env table, “who calls whom”. |

---

## Wave 1 — Architecture truth (docs only, fast clarity)

Add [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md):

- **Three entry points:** CLI/Control API → `shorts_pipeline` | `long_video_pipeline` | `movie_pipeline` → `ProductionDirector`
- **Two reuse indexes:** `PublishReuseService` vs `CinemaCanonReuseService` (never cross-lookup)
- **One media spine:** diagram + table of env vars (`OPENROUTER_*`, `CLAWUPLOAD_CINEMA_VISUAL_BACKEND`, `CLAWUPLOAD_CONTINUITY_MODE`, `COMFYUI_*`)
- **Explicit non-goals:** Runway/Veo removed; Shorts/Long control flow not merged into director

Link from [`AGENTS.md`](AGENTS.md), [`harness/state/AGENT_ROUTING.md`](harness/state/AGENT_ROUTING.md), [`README.md`](README.md).

Update [`docs/PRODUCT_LENS.md`](docs/PRODUCT_LENS.md), [`docs/OPERATIONS_MANUAL.md`](docs/OPERATIONS_MANUAL.md), [`harness/state/PRODUCTION_HARNESS.md`](harness/state/PRODUCTION_HARNESS.md), [`docs/STUDIO_CAPABILITY_MATRIX.md`](docs/STUDIO_CAPABILITY_MATRIX.md): remove Runway/Veo rows; cinema scene production = **OpenRouter + optional ComfyUI + placeholder**.

---

## Wave 2 — Delete confusion (Runway/Veo)

- Delete [`app/services/production_harness/adapters/runway_backend.py`](app/services/production_harness/adapters/runway_backend.py), [`veo_backend.py`](app/services/production_harness/adapters/veo_backend.py)
- Simplify [`model_router.py`](app/services/production_harness/model_router.py) to branches: `openrouter` | `comfyui` | `placeholder` (unknown → placeholder + warning)
- Adjust [`continuity_profile.py`](app/services/production_harness/continuity_profile.py) if any default backend strings mention runway/veo
- Update tests (only [`test_model_router.py`](tests/test_services/test_model_router.py) today)

---

## Wave 3 — `services/studio_media` package (consolidation)

Create **`app/services/studio_media/`**:

| Module | Contents |
|--------|----------|
| `protocol.py` | `VisualBackend` Protocol with **real** signatures (`output_path`, optional `refs`, `video_config`) matching [`movie_assembler`](app/services/cinema/movie_assembler.py) usage |
| `placeholder.py` | Move `write_placeholder_still` from [`openrouter_visual_backend.py`](app/services/cinema/openrouter_visual_backend.py) + `PlaceholderVisualBackend` from harness adapters |
| `openrouter.py` | Single `OpenRouterVisualBackend` (body of current `OpenRouterCinemaBackend`) |
| `comfyui.py` | `ComfyUIVisualBackend` + import from [`comfyui_client.py`](app/services/production_harness/comfyui_client.py) (client can stay in harness or move here—prefer **move** for “all visuals in studio_media”) |
| `router.py` | `resolve_visual_backend(backend_name: str | None) -> VisualBackend` (logic from current `ModelRouter.resolve`) |
| `api.py` | Optional narrow public surface for agents: `resolve_visual_backend`, types only |

**Wire callers:**

- [`ProductionDirector`](app/services/production_harness/director.py): `from services.studio_media.router import resolve_visual_backend` using `plan.effective_backend` from VCE
- [`model_router.py`](app/services/production_harness/model_router.py): become **thin deprecated shim** re-exporting `studio_media.router` (one release) or delete and update imports in tests/director only
- [`visual_backend.py`](app/services/cinema/visual_backend.py): re-export Protocol + backends from `studio_media` for import stability, or delete wrappers if only one caller remains
- Remove empty [`production_harness/adapters/`](app/services/production_harness/adapters/) package after migration

**Publish spine (minimal touch, best practice):**

- Add at bottom of [`image_generator.generate_single_image`](app/services/media/image_generator.py): no move of logic required in wave 1; **document** that cinema and publish both ultimately use this function.
- Optional small refactor: extract shared “build OpenRouter image request” into `studio_media/openrouter.py` and call from `image_generator` **only if** diff stays tiny and tests stay green (skip if it would touch scene_builder contracts).

---

## Wave 4 — VCE / phases alignment

Update [`harness/state/phases.json`](harness/state/phases.json) `product_invariants.visual_continuity`:

- `lite_backend`: `openrouter`
- `full_backend`: `comfyui` (local only)
- Remove narrative implying third-party video APIs

[`capability_resolver.py`](app/services/production_harness/capability_resolver.py): keep ComfyUI pairing for `full`; ensure warnings never mention Runway/Veo.

---

## Wave 5 — Verification (no new sensor)

Per your choice: **no** “one OpenRouter spine” harness sensor yet.

- Update/move tests: `tests/test_services/test_model_router.py` → `tests/test_studio_media/test_router.py`
- Keep existing harness/cinema tests green
- `bash harness/verify.sh` + full pytest

---

## Risk and boundaries

| Risk | Mitigation |
|------|------------|
| AGENTS zero-touch on shorts/long | Do not change `scene_builder` / pipeline stage order; only consolidate cinema-side imports and delete dead adapters |
| Import churn | Keep `services.cinema.visual_backend` re-exports one release if external refs exist |
| ComfyUI still “second path” | Document clearly: **not** OpenRouter; only for `CLAWUPLOAD_CONTINUITY_MODE=full` + `COMFYUI_BASE_URL` |

---

## Suggested commit sequence (after implementation)

1. `docs: add ARCHITECTURE.md and remove Runway/Veo from operator docs`
2. `refactor(studio_media): consolidate visual backends; remove runway/veo adapters`
3. `chore: wire director and VCE to studio_media router`

---

## Out of scope (this initiative)

- Rewriting Shorts/Long pipelines or merging them into `ProductionDirector`
- P3/P5 topic HTTP/UI
- New `pairing_fitness`-style sensor for OpenRouter spine
- Deleting ComfyUI / `full` mode (you chose to keep optional local ComfyUI)