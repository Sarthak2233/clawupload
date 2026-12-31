# Capability pairing (Colab Compute Hub → OpenRouter → Safety Net)

Rules for `CapabilityResolver`, `ComputeHubClient`, and operator UI warnings. See [`product_invariants.visual_continuity`](phases.json), [`product_invariants.compute_hub`](phases.json), and [`product_invariants.movie_voice`](phases.json).

## Default Compute Policy (Branch `colab-compute-hub`)
- **Config precedence:** `Non-empty Env Var` → `StudioState (output/studio_state.json)` → `Built-in Default`.
- **Per-task boolean routes:** `compute_hub.route.{llm,image,video,voice,transcribe,lipsync}` switch each call independently between **Colab Hub** (`true`) and **Budget OpenRouter / `gTTS`** (`false`).
- **No orphan jobs:** Live pipelines pass `enqueue_if_offline=False`. Only explicit `studio hub export` or `tpu_media_policy: "defer_to_t4"` writes to `jobs/pending/` without a live GPU.
- **Zero local AI models by default:** `COLAB_HUB_SKIP_LOCAL_AI=1` skips local XTTS/Ollama/ComfyUI probes. No ngrok/Cloudflare tunnels.

## Hardware Profiles & TPU Policy

| Runtime | Capabilities | Notes |
|---|---|---|
| `free_t4` (15 GB VRAM / 12.7 GiB RAM) | `hello_gpu`, `llm_batch`, `tts_batch`/`xtts_batch`, `tts_voice_design`, `musetalk_lipsync`, `whisper_transcribe`, `comfy_still`, `comfy_clip` *(opt-in)*, `python_script` | Stage-batched VRAM unloading. `comfy_clip` off by default (`allow_free_t4_clips=false`). `MuseTalk` (MIT) runs lip-sync post-pass at \$0 when enabled. |
| `free_tpu_v5e1` (16 GiB HBM, BF16) | **`llm_batch`, `hello_gpu`, `python_script` ONLY** | Media/audio follow `tpu_media_policy`: `openrouter` (fail over immediately) or `defer_to_t4` (queue for next Free T4 session). |
| `pro_l4` (24 GB VRAM) | All GPU tasks + `musetalk_lipsync` + `blender_render` | `qwen3:14b`, `FLUX` GGUF/FP8, `Wan 2.1/2.2 14B` GGUF Q5/Q6. |
| `pro_a100` (40–80 GB VRAM) | All GPU tasks + `musetalk_lipsync` + `train_lora` | `Wan 2.1/2.2 14B` FP8 720p, LoRA training, Blender Cycles. |

## All-Video Movie Lip-Sync & Failover Matrix (Plan 3)

| Layer | Condition | Model / Cost |
|---|---|---|
| Bulk silent video | All shots (`all_video`) or flagged (`hybrid`) | OpenRouter **`bytedance/seedance-2.5-flash`** silent (\$0.06726/s 480p · \$0.143/s 720p, `frame_images[first_frame]`; `seedance-1-5-pro` retired Nov 2026) |
| Lip-sync Tier 1 | Talking close-up/medium + `route.lipsync=true` + GPU Hub live | Free Colab `T4` **`MuseTalk`** (MIT, **\$0**, exact `Qwen3-TTS` WAV) |
| Lip-sync Tier 2 (480p) | Hub offline + within `max_movie_cost_usd` | OpenRouter **`alibaba/happywan`** (~\$0.05/s, audio ref; logs `voice_timbre_warning`) |
| Lip-sync Tier 2 (720p) | Hub offline + within `max_movie_cost_usd` | OpenRouter **`google/gemini-omni-1.2-flash`** (\$0.0695/s, native audio; logs `voice_timbre_warning`) |
| Budget Cap Guard | Failover exceeds `max_movie_cost_usd` (\$20 default) | Keep silent clip + locked voice WAV, record `lipsync_pending` |

## Voice Synthesis Pairing Matrix (Unified `voice.provider`)

One canonical engine ID stored in `voice.provider` (`colab_hub:*` | `openrouter:*` | `gtts`) powers Shorts, Long, and Movie; whatever you select acts as the main engine. Local laptop XTTS has been removed (`xtts_v2` lives strictly inside Colab Hub).

| Mode | Condition | Engine / License |
|---|---|---|
| `multi_tts_hub` | `colab_hub:*` selected + GPU Colab Hub online + `route.voice=true` + voice seeds/presets ready | `qwen3_tts` (**Apache 2.0**, default), `kokoro` (Apache 2.0), `zonos` (Apache 2.0), `xtts_v2` (opt-in CPML non-commercial) |
| `multi_openrouter_tts` | `openrouter:<slug>` selected directly, OR `colab_hub:*` offline/fails with `voice.openrouter_fallback_enabled=true` + `OPENROUTER_API_KEY` | OpenRouter `POST /api/v1/audio/speech` (default fallback `inworld/tts-2-flash`, live catalog via `GET /api/v1/audio/speech/models`) |
| `narrator_gtts` | `gtts` selected directly, or Colab/OpenRouter unavailable | Free CPU `gTTS` safety net |

## Live OpenRouter Pricing & Vertical Estimator
- `app/utils/openrouter_pricing.py` fetches live rates (30-min TTL cache, `model_capabilities.yaml` offline fallback) from `GET /api/v1/models` (Text/LLM + Image), `GET /api/v1/videos/models` (Video & Lip-Sync), and `GET /api/v1/audio/speech/models` (Voice/TTS).
- `GET /v1/pricing/estimate` (`vertical_cost_estimator.py`) returns itemized USD estimates for Shorts, Long, and Cinema (`$0.00` for online Colab Hub or `gTTS` lines, plus `if_colab_offline_usd` failover preview).

## Visual Modes & Pairings

| Requested | Hub / ComfyUI | OpenRouter | Result |
|---|---|---|---|
| `colab_hub` | GPU hub online + `route.image=true` | any | effective `colab_hub` (budget OpenRouter failover armed) |
| `colab_hub` | hub offline / TPU (`openrouter`) | key configured | effective `openrouter` + warning |
| `colab_hub` | hub offline | missing key | effective `placeholder` + warning |
| `full` | ComfyUI online | any | effective `full`, backend `comfyui` |
| `full` | ComfyUI offline | — | block render unless `CLAWUPLOAD_CONTINUITY_ALLOW_DOWNGRADE=1` → lite |
| `lite` | any | image + i2v supported | effective `lite`, backend `openrouter` |
| `off` | any | any | placeholder visuals |

Model defaults & budget failover: [`app/configs/model_capabilities.yaml`](../../app/configs/model_capabilities.yaml).  
Colab hardware profiles: [`config/colab_hub/profiles.yaml`](../../config/colab_hub/profiles.yaml).  
Plain-English guide: [`docs/COMPUTE_HUB_GUIDE.md`](../../docs/COMPUTE_HUB_GUIDE.md).
