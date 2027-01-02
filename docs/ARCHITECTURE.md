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
                                      ├─ colab_hub ──► Google Drive mailbox (zero tunnel) → OpenRouter failover
                                      ├─ openrouter ──► image_generator / openrouter_video_generator
                                      ├─ placeholder ──► PIL placeholder stills
                                      └─ comfyui ──► optional direct ComfyUI HTTP queue (full mode)
```

| Env | Purpose |
|-----|---------|
| `COLAB_HUB_ENABLED` / `COLAB_HUB_DIR` | Zero-tunnel Google Colab Batch Compute Hub (`compute_hub` ↔ `MyDrive/ai-compute-hub/` via `rclone`) |
| `COLAB_HUB_SKIP_LOCAL_AI` | Default `1` — skips local XTTS/Ollama/ComfyUI probes |
| `COLAB_HUB_FAILOVER_TO_OPENROUTER` | Default `1` — direct OpenRouter failover (+ `gTTS` voice fallback) when hub offline/failed/timeout |
| `OPENROUTER_API_KEY` | Tier 2 cloud fallback + publish image/video via OpenRouter |
| `OPENROUTER_IMAGE_MODEL` / `OPENROUTER_VIDEO_MODEL` | Model ids; paired in `configs/model_capabilities.yaml` |
| `CLAWUPLOAD_CINEMA_VISUAL_BACKEND` | `colab_hub` \| `openrouter` \| `comfyui` \| `placeholder` |
| `CLAWUPLOAD_CONTINUITY_MODE` | `off` \| `lite` \| `full` |
| `COMFYUI_BASE_URL` | Optional direct URL for local ComfyUI (`full` only) |
| `COMFYUI_WORKFLOW_STILL_JSON` | Exported API workflow for still generation |

**Non-goals:** Third-party cinema video APIs (Runway/Veo) and persistent ngrok/Cloudflare tunnels into Colab are not supported. Shorts/Long pipeline stage order is not merged into `ProductionDirector`.

## Harness vs cinema vs catalog vs compute hub

| Package | Role |
|---------|------|
| `compute_hub/` | Zero-tunnel Drive mailbox client (`env > StudioState > default`), `inputs/` asset staging, boolean `route.*` toggles, `llm_hook.py`, `STOP` sentinel |
| `production_harness/` | Director, approvals, VCE `CapabilityResolver`, QC, repair — **imports** `studio_media` |
| `cinema/` | Beat sheet (`dialogue[]` + `location_id`), shot list, continuity audit, `dialogue_audio.py`, `movie_assembler` (`director_camera_mode`, no forced zoom) |
| `universe/` | YAML bible/characters/locations/series, `portrait.py` canon packs, `location_plate.py`, `voice_seed.py` (`Qwen3-TTS VoiceDesign`) |
| `studio_catalog/` | Blob store + vertical-local reuse APIs |
| `studio_media/` | Visual backend protocol, `colab_hub`, OpenRouter, placeholder, ComfyUI, `resolve_visual_backend` |

## Further reading

- Operator commands: [`OPERATIONS_MANUAL.md`](OPERATIONS_MANUAL.md)
- Product intent: [`PRODUCT_LENS.md`](PRODUCT_LENS.md)
- Director stages: [`harness/state/PRODUCTION_HARNESS.md`](../harness/state/PRODUCTION_HARNESS.md)
- Capability matrix: [`STUDIO_CAPABILITY_MATRIX.md`](STUDIO_CAPABILITY_MATRIX.md)