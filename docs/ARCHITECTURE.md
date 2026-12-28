# ClawUpload architecture (vertical map)

One-page map of how CLI, pipelines, reuse indexes, and shared media generation connect. Phase truth: [`harness/state/phases.json`](../harness/state/phases.json).

## Three entry points

| Vertical | Pipeline | Orchestration |
|----------|----------|----------------|
| Shorts | `shorts_pipeline` | Channel topics → scene builder → composers |
| Long-form | `long_video_pipeline` | Niche topics → scene builder → composers |
| Cinema | `movie_pipeline` | Universe/series → `ProductionDirector` (harness) |

Control plane: `./run.sh` CLI and FastAPI `control_api` + `client/` studio-remote PWA on Tailscale. UI contract: [`harness/state/CONTROL_PLANE_UI.md`](../harness/state/CONTROL_PLANE_UI.md). Compose service `control_api` serves `/v1` and built `client/dist`. Setup and Health live under More; Cinema can create universes and character portraits through the same API.

## Two reuse indexes (never cross-lookup)

| Vertical | Service | Index |
|----------|---------|--------|
| Publish (Shorts/Long) | `PublishReuseService` | `publish_generations` (cross-channel exact, then similar prompt) |
| Cinema | `CinemaCanonReuseService` | `cinema_generations` |

Shared `media_blobs` is archive deduplication only, not a cross-vertical lookup.

## One media spine (`services/studio_media`)

Cinema scene stills/clips route through **`studio_media`** backends. Publish continues through `scene_builder` → `image_generator` / `openrouter_video_generator`; those generators are the same OpenRouter implementation cinema uses (no duplicate harness adapters).

```
CLI / Control API
       │
       ├─ shorts_pipeline ──► scene_builder ──► image_generator / openrouter_video_generator
       ├─ long_video_pipeline ──► scene_builder ──► (same generators)
       └─ movie_pipeline ──► ProductionDirector ──► resolve_visual_backend()
                                      │
                                      ├─ openrouter ──► image_generator / openrouter_video_generator
                                      ├─ placeholder ──► PIL placeholder stills
                                      └─ comfyui ──► local ComfyUI HTTP queue (full mode)
```

| Env | Purpose |
|-----|---------|
| `OPENROUTER_API_KEY` | Lite continuity + publish image/video via OpenRouter |
| `OPENROUTER_IMAGE_MODEL` / `OPENROUTER_VIDEO_MODEL` | Model ids; paired in `configs/model_capabilities.yaml` |
| `CLAWUPLOAD_CINEMA_VISUAL_BACKEND` | `placeholder` \| `openrouter` \| `comfyui` |
| `CLAWUPLOAD_CONTINUITY_MODE` | `off` \| `lite` \| `full` |
| `COMFYUI_BASE_URL` | Tailscale URL for local ComfyUI (`full` only) |
| `COMFYUI_WORKFLOW_STILL_JSON` | Exported API workflow for still generation |

**Non-goals:** Third-party cinema video APIs (Runway/Veo) are not supported. Shorts/Long pipeline stage order is not merged into `ProductionDirector`.

## Harness vs cinema vs catalog

| Package | Role |
|---------|------|
| `production_harness/` | Director, approvals, VCE `CapabilityResolver`, QC, repair — **imports** `studio_media` |
| `cinema/` | Beat sheet, shot list, continuity audit, `movie_assembler` |
| `studio_catalog/` | Blob store + vertical-local reuse APIs |
| `studio_media/` | Visual backend protocol, OpenRouter, placeholder, ComfyUI, `resolve_visual_backend` |

## Further reading

- Operator commands: [`OPERATIONS_MANUAL.md`](OPERATIONS_MANUAL.md)
- Product intent: [`PRODUCT_LENS.md`](PRODUCT_LENS.md)
- Director stages: [`harness/state/PRODUCTION_HARNESS.md`](../harness/state/PRODUCTION_HARNESS.md)
- Capability matrix: [`STUDIO_CAPABILITY_MATRIX.md`](STUDIO_CAPABILITY_MATRIX.md)