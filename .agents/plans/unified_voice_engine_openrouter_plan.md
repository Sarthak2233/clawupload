# Implementation Plan: Unified Voice Engine + Live OpenRouter Pricing & Per-Vertical Cost Estimator

## Goal Description

This plan delivers two tightly connected upgrades across **Shorts**, **Long**, and **Cinema (Movie)** with zero duplicate dropdowns and zero stale hardcoded pricing:

1. **Unified Voice Engine (Colab Hub + OpenRouter TTS + gTTS) & Local XTTS Removal**
   - Replace the two competing voice dropdowns (`voice.provider` and `compute_hub.tts_engine`) and legacy local laptop XTTS (`voice.xtts_service_url`) with **one canonical voice engine picker** flagged by backend: **Colab Hub** (`qwen3_tts`, `kokoro`, `zonos`, `xtts_v2`), **OpenRouter** (live-discovered via `GET /api/v1/audio/speech/models` + curated fallback), and **Free CPU** (`gtts`).
   - **Whatever you select acts as the main voice engine** — no override from another tab.
   - **One engine voices every character** in Movie dialogue using `speaker_wav` (Colab cloning) or `voice_preset` (Kokoro / OpenRouter TTS).
2. **Live OpenRouter Pricing Catalog & Per-Vertical Cost Estimator (Text + Image + Video + Voice/TTS + Lip-Sync)**
   - Move pricing out of static-only YAML by fetching live OpenRouter rates across **all 4 modalities** (keeping `app/configs/model_capabilities.yaml` strictly as the offline/unauthenticated fallback).
   - Display a **live itemized cost estimator** tailored to the chosen vertical (**Shorts**, **Long**, or **Cinema**), reacting to your selected models, scene/image counts, script length, duration, render mode, and whether Colab Hub is online (\$0 for Colab/gTTS tasks).

---

## User Review Required

> [!IMPORTANT]
> **Local XTTS removal (breaking change for legacy local setups):**
> `voice.xtts_service_url`, `XTTS_SERVICE_URL` env override, `_check_xtts_service`, `_generate_xtts`, and `_generate_xtts_streaming` will be removed from active routing, Control API, CLI `status`, and `client/` UI. `xtts_v2` remains strictly inside **Compute Hub (Colab)** (`colab_hub:xtts_v2`, CPML non-commercial). Existing `studio_state.json` entries with `"provider": "xtts"` auto-normalize to `"colab_hub:xtts_v2"`.

> [!NOTE]
> **Unified Voice Engine Routing (`.env` > channel > global > default):**
> ```mermaid
> flowchart TD
>     A["Selected main engine: voice.provider"] --> B{"Starts with openrouter:?"}
>     B -- Yes --> C["OpenRouter POST /api/v1/audio/speech"]
>     C -- OK --> Z["Return WAV (cached by engine + preset/speaker + lang)"]
>     C -- "Fail / No key" --> G["gTTS (free CPU)"]
>
>     B -- No --> D{"Equals gtts?"}
>     D -- Yes --> G
>
>     D -- "No (colab_hub:*)" --> E{"Colab Hub online AND route.voice ON?"}
>     E -- Yes --> F["Colab Hub tts_batch (selected engine)"]
>     F -- Hit --> Z
>     F -- "Fail / Timeout" --> H{"OpenRouter fallback ON AND key present?"}
>     E -- No --> H
>     H -- Yes --> C2["OpenRouter fallback (voice.openrouter_tts_model)"]
>     C2 -- OK --> Z
>     C2 -- Fail --> G
>     H -- No --> G
> ```

> [!NOTE]
> **Live OpenRouter Pricing Sources (YAML = offline fallback only):**
> | Modality | Live OpenRouter Endpoint | Pricing Fields Parsed |
> | --- | --- | --- |
> | **Text / LLM** | `GET /api/v1/models` | `pricing.prompt` & `pricing.completion` (USD/token; `"0"` = free, `"-1"` = dynamic router) |
> | **Image** | `GET /api/v1/models` (`output_modalities` includes `"image"`) | `pricing.image` / `pricing.imageOutput` / `pricing.imageToken` / `pricing.request` |
> | **Video & Lip-Sync** | `GET /api/v1/videos/models` | Per-second / per-resolution rate table |
> | **Voice / TTS** | `GET /api/v1/audio/speech/models` | Per-char or per-token rate + supported `voices` & formats |
>
> Because OpenRouter exposes all three catalog endpoints publicly (and accepts the bearer key when present), the studio fetches live rates into an in-memory TTL cache (30 min, bypassed via `?refresh=1`) and tags every line item with its provenance badge: **`live`**, **`yaml_fallback`**, **`free`**, **`dynamic_router`**, or **`colab_hub`**.

> [!WARNING]
> **Verified budget TTS models (used as curated fallback when offline):**
> - `inworld/tts-2-flash` — **\$15 / 1M chars** (~\$0.014 per 1-min Short, ~\$0.14 per 10-min video)
> - `inworld/tts-2` — **\$20 / 1M chars** (~\$0.018 per Short, ~\$0.18 per 10-min video)
> - `google/gemini-3.8-flash-lite-tts` / `google/gemini-3.8-flash-tts` — **\$0.50 / 1M input + \$9 / 1M output tokens**

---

## Open Questions

> [!IMPORTANT]
> Please confirm these 3 defaults before I start editing:
> 1. **OpenRouter TTS fallback default** (applies *only* when a `colab_hub:*` engine is main and Colab is offline/fails):
>    - **(a) Recommended: `ON`** (`voice.openrouter_fallback_enabled: true`, gated on `compute_hub.failover_to_openrouter` + `OPENROUTER_API_KEY`, default model `inworld/tts-2-flash`) — avoids robotic `gTTS` on unattended runs (~ \$0.014/Short); drops to `gTTS` if key missing or error.
>    - **(b) `OFF`** — strictly \$0 voice spend unless enabled (drops straight to `gTTS`).
> 2. **Default main engine (`voice.provider`) on fresh installs:**
>    - **(a) Recommended: `colab_hub:qwen3_tts`** (matches Colab-first policy; auto-falls back when offline).
>    - **(b) `gtts`** (zero-cost CPU default until switched).
> 3. **Default OpenRouter fallback TTS model slug:**
>    - **(a) Recommended: `inworld/tts-2-flash`** (predictable per-character pricing).
>    - **(b) `google/gemini-3.8-flash-lite-tts`** (token-based).

---

## Proposed Changes

Ordered bottom-up to preserve strict downward layering (`cli` / `control_api` → `pipelines` → `services` → `core` / `utils`). Putting `openrouter_pricing.py` under `app/utils/` (right next to `app/utils/openrouter.py`) lets `services.audio`, `services.cinema`, and `services.control_plane` share one pricing truth with zero circular imports.

### 1. Core State, Capabilities Fallback & Live OpenRouter Pricing Catalog

#### [MODIFY] [state.py](file:///home/sarakb/projects/clawupload/app/core/state.py)
- Drop `xtts_service_url` from `DEFAULT_STATE["voice"]` and add:
  ```python
  "voice": {
      "provider": "colab_hub:qwen3_tts",  # colab_hub:<engine> | openrouter:<slug> | gtts
      "language": "en",
      "base_speed": 1.0,
      "speaker_wav": "/app/voices/my_voice.wav",
      "openrouter_fallback_enabled": True,  # per Open Question #1
      "openrouter_tts_model": "inworld/tts-2-flash",
      "openrouter_voice": "",
  },
  ```
- Keep `compute_hub.route.voice` (Colab voice switch when a `colab_hub:*` engine is selected) and keep `compute_hub.tts_engine` in `DEFAULT_STATE` purely for legacy compatibility with `compute_hub/client.py` (hidden from UI schema).

#### [MODIFY] [model_capabilities.yaml](file:///home/sarakb/projects/clawupload/app/configs/model_capabilities.yaml)
- Add offline fallback `tts_defaults` (`fallback_model`, `curated_openrouter_models`), `tts_pricing_per_million_chars` (`inworld/tts-2-flash: 15.0`, `inworld/tts-2: 20.0`), and `tts_pricing_per_million_tokens` (fallback for Gemini Flash TTS).

#### [NEW] `app/utils/openrouter_pricing.py`
Shared live pricing & model discovery client (zero circular imports, zero secret logging):
- Fetches & caches (30-min TTL, thread-safe, 8s timeout, `force_refresh=True` bypass):
  - `get_text_and_image_catalog(*, force_refresh=False)` → `GET https://openrouter.ai/api/v1/models`
    - Indexes every model's `prompt` / `completion` USD-per-token rates (`"0"` → `free`, `"-1"` → `dynamic_router`).
    - Flags image-output models (`"image"` in `architecture.output_modalities`) with parsed `image_usd` (`imageOutput` / `image` / `request`).
  - `get_video_catalog(*, force_refresh=False)` → `GET https://openrouter.ai/api/v1/videos/models`
    - Defensively extracts per-second / per-resolution USD pricing and supported resolutions.
  - `get_tts_catalog(*, force_refresh=False)` → `GET https://openrouter.ai/api/v1/audio/speech/models`
    - Defensively extracts model slug, display name, pricing (per-char or per-token), supported `voices`, and `supported_formats`.
- Helper resolvers returning `(rate, source, label)` where `source` is `"live" | "yaml_fallback" | "free" | "dynamic_router"`:
  - `resolve_llm_pricing(model_slug) -> LlmPricing`
  - `resolve_image_pricing(model_slug) -> ImagePricing`
  - `resolve_video_pricing(model_slug, resolution="720p") -> VideoPricing`
  - `resolve_tts_pricing(model_slug) -> TtsPricing`
- Never throws on network/parse errors — falls back cleanly to `model_capabilities.yaml` and records `source="yaml_fallback"`.

---

### 2. Audio Services: OpenRouter TTS Client & Unified Router

#### [NEW] `app/services/audio/openrouter_tts.py`
Reuses [openrouter.py](file:///home/sarakb/projects/clawupload/app/utils/openrouter.py) and `utils/openrouter_pricing.py`:
- `normalize_openrouter_slug(raw: str) -> str`
- `list_openrouter_tts_models(*, force_refresh=False) -> tuple[list[dict[str, Any]], str]` (delegates to `openrouter_pricing.get_tts_catalog()`, merges curated fallback list when offline, tags every entry `backend: "openrouter"`, `flag: "OpenRouter"`, `id: f"openrouter:{slug}"`).
- `synthesize_openrouter_tts(text, output_path, *, model, voice=None, speed=1.0, response_format="mp3", timeout=90) -> bool`:
  - `POST https://openrouter.ai/api/v1/audio/speech` with `openrouter_headers()`, retrying transient 429/5xx via `utils.retry` and retrying once without `speed` if HTTP 400 rejects it.
  - Accepts raw audio bytes or JSON signed `audio_url`, converts to canonical WAV via `pydub.AudioSegment`.
  - Never logs secrets; returns `False` on error so caller drops cleanly to `gTTS`.

#### [MODIFY] [voice_generator.py](file:///home/sarakb/projects/clawupload/app/services/audio/voice_generator.py)
- Add `normalize_voice_engine(raw)` and `parse_voice_engine(raw) -> tuple[backend, engine]`:
  - `"colab_hub:qwen3_tts"` → `("colab_hub", "qwen3_tts")`
  - `"openrouter:inworld/tts-2-flash"` → `("openrouter", "inworld/tts-2-flash")`
  - `"gtts"` / `"gtts_fallback"` → `("gtts", "gtts")`
  - Legacy `"qwen3_tts" | "kokoro" | "zonos" | "xtts_v2"` → `("colab_hub", raw)`
  - Legacy `"xtts"` → `("colab_hub", "xtts_v2")`
  - Bare slug containing `"/"` → `("openrouter", raw)`
- Update `VoiceConfig`: remove `xtts_service_url`; add `voice_preset`, `openrouter_fallback_enabled`, `openrouter_tts_model`, `openrouter_voice`.
- Include `voice_preset` / `openrouter_voice` in `_content_hash` so different characters sharing one engine never share a cached WAV.
- Remove `_check_xtts_service`, `_generate_xtts`, `_generate_xtts_streaming`, and local XTTS probe in `generate_all_scene_voices`.
- Update `generate_scene_voice` to follow the exact single-engine diagram above, emitting accurate `emit_route_decision(task_type="tts_batch", chosen_backend=..., model=..., reason=...)`.

---

### 3. Shared Live Cost Estimator (Shorts, Long, Cinema)

#### [MODIFY] [cost_estimator.py](file:///home/sarakb/projects/clawupload/app/services/cinema/cost_estimator.py)
- Update `video_rate_per_sec(...)` and `still_rate_usd(...)` to consult `utils.openrouter_pricing` first (with `model_capabilities.yaml` as fallback), keeping existing function signatures and `MovieSpendLedger` behavior 100% compatible.
- Extend `estimate_movie_cost(...)` / `MovieCostEstimate` with optional `llm_usd`, `tts_usd`, and `pricing_sources: dict[str, str]` (defaulting gracefully for existing callers).

#### [NEW] `app/services/control_plane/vertical_cost_estimator.py`
Unified per-vertical estimator returning itemized USD breakdowns for **`shorts`**, **`long`**, and **`movie`**:
- Reads live effective routing from `effective_config.build_effective_model_map(channel)` + `resolve_effective_voice(channel)`.
- Uses `utils.openrouter_pricing` for every OpenRouter-routed task, and charges **\$0.00** for tasks currently running on **Colab Hub** (online) or **`gTTS`**.
- Also computes an optional `if_colab_offline_usd` note whenever a task is currently \$0 on Colab Hub so you can see the API failover price upfront.
- Pipeline token / unit assumptions (transparent and displayed in `unit_label`):
  - **Shorts (`9:16`)**: Script LLM (~1.2k in / 600 out tokens) + Title LLM (~300 in / 60 out) + `num_images` stills + `max(0, num_scenes - num_images)` × 5s video clips + Voice/TTS (`prompt_chars` if typed, else `num_scenes * 140` chars) + deposit fee (`5.5%`).
  - **Long (`16:9`)**: Script LLM (~4k in / 2.5k out tokens) + Title LLM (~400 in / 80 out) + `num_images` stills + `max(0, num_scenes - num_images)` × 5s video clips + Voice/TTS (`prompt_chars` if typed, else `num_scenes * 280` chars) + deposit fee.
  - **Movie (`cinema`)**: Wraps `estimate_movie_cost(...)` + Script/Beat-Sheet/Casting LLM (~8k in / 4k out tokens) + Dialogue TTS (`duration_sec * 13` chars estimate) + Stills + Video (`hybrid` vs `all_video`) + Lip-sync failover (`MuseTalk $0` when online else live OpenRouter rate) + deposit fee + `retake_multiplier` + hard spend cap check.
- Returns:
  ```json
  {
    "pipeline": "shorts",
    "channel": "TOPICSDIGEST",
    "total_1x_usd": 0.0842,
    "total_with_retakes_usd": 0.0842,
    "deposit_fee_pct": 5.5,
    "if_colab_offline_usd": 0.0987,
    "catalog_sources": { "text": "live", "image": "live", "video": "live", "voice": "live" },
    "items": [
      { "task": "script", "label": "Script & Title LLM", "backend": "openrouter", "model": "...", "quantity": 1, "unit_label": "~1.5k in / 660 out tok", "unit_price_label": "free", "cost_usd": 0.0, "source": "free" },
      { "task": "image", "label": "Still Images", "backend": "openrouter", "model": "google/gemini-2.5-flash-image", "quantity": 4, "unit_label": "4 stills", "unit_price_label": "$0.01/img", "cost_usd": 0.04, "source": "live" },
      { "task": "video", "label": "Video Clips", "backend": "openrouter", "model": "bytedance/seedance-1-5-pro", "quantity": 10, "unit_label": "2 clips × 5s", "unit_price_label": "$0.0115/s", "cost_usd": 0.1153, "source": "live" },
      { "task": "voice", "label": "Voice / TTS", "backend": "openrouter", "model": "inworld/tts-2-flash", "quantity": 840, "unit_label": "~840 chars", "unit_price_label": "$15/1M chars", "cost_usd": 0.0126, "source": "live" }
    ]
  }
  ```

---

### 4. Effective Config, Control API & Movie Dialogue Routing

#### [MODIFY] [effective_config.py](file:///home/sarakb/projects/clawupload/app/services/control_plane/effective_config.py)
- Drop `voice.xtts_service_url`; add `voice.openrouter_fallback_enabled`, `voice.openrouter_tts_model`, `voice.openrouter_voice` to `CONFIG_ALLOWLIST` and `ENV_OVERRIDE_MAP` (plus optional `CLAWUPLOAD_VOICE_PROVIDER`).
- Add `resolve_effective_voice(channel) -> dict[str, Any]` (single source of truth for selected engine, effective backend/model, reason, OpenRouter readiness, Colab status).
- Add `build_voice_catalog(channel, *, force_refresh=False)` combining Colab Hub engines, OpenRouter-flagged TTS models (with live pricing labels & voices), and `gtts`. Preserves any custom saved `openrouter:<slug>` in the list so UI never drops it.
- Enrich `build_effective_model_map(channel)` entries with `unit_price_label` and `pricing_source` from `utils.openrouter_pricing` (zero extra network calls thanks to TTL cache).
- Update `apply_pipeline_state_overrides(...)` to pass normalized `voice.provider` + OpenRouter fallback keys and drop `xtts_service_url`.

#### [MODIFY] [setup_status.py](file:///home/sarakb/projects/clawupload/app/services/control_plane/setup_status.py) & [studio_status.py](file:///home/sarakb/projects/clawupload/app/services/control_plane/studio_status.py)
- In **Voice & Audio**: replace `voice.provider` options with `options_source: "voice_models"`, remove `voice.xtts_service_url`, add `voice.openrouter_fallback_enabled`, `voice.openrouter_tts_model` (`options_source: "openrouter_voice_models"`), and `voice.openrouter_voice`.
- In **Compute Hub (Colab)**: remove the duplicate `compute_hub.tts_engine` dropdown and clarify `compute_hub.route.voice` help text.
- Replace `xtts_online` / `_check_xtts_service` in `studio_status.py` and `build_setup_checklist()` with `resolve_effective_voice(active)`.

#### [MODIFY] [main.py](file:///home/sarakb/projects/clawupload/app/control_api/main.py)
- Update `GET /v1/voice` to return `resolve_effective_voice(active)`.
- Add `GET /v1/voice/models?channel=<CH>&refresh=0|1` (bearer-protected).
- Add `GET /v1/pricing/estimate?pipeline=shorts|long|movie&channel=<CH>&num_scenes=&num_images=&duration_sec=&render_mode=&resolution=&prompt_chars=&refresh=0|1` (bearer-protected).
- Ensure `PATCH /v1/config` normalizes `voice.provider` and accepts the new OpenRouter TTS keys.

#### [MODIFY] [dialogue_audio.py](file:///home/sarakb/projects/clawupload/app/services/cinema/dialogue_audio.py), [voice_fallback_resolver.py](file:///home/sarakb/projects/clawupload/app/services/universe/voice_fallback_resolver.py), [assembly_mode.py](file:///home/sarakb/projects/clawupload/app/services/cinema/assembly_mode.py), [director.py](file:///home/sarakb/projects/clawupload/app/services/production_harness/director.py), [voice_seed.py](file:///home/sarakb/projects/clawupload/app/services/universe/voice_seed.py), [cli/main.py](file:///home/sarakb/projects/clawupload/app/cli/main.py)
- `dialogue_audio.py`: stop flattening engines to `"xtts"`; route every turn through **one** studio-selected `VoiceConfig`, swapping only `speaker_wav`, `voice_preset`, `emotion`, and `pace` per character.
- `voice_fallback_resolver.py`: remove `_check_xtts_service` / `xtts_service_url`; emit `multi_tts_hub` | `multi_openrouter_tts` | `narrator_gtts` from `resolve_effective_voice()`.
- `assembly_mode.py`: treat `multi_openrouter_tts` as `dialogue_movie`.
- `director.py`: remove `xtts_url` lookup.
- `cli/main.py`: replace XTTS health row in `studio status` with unified effective voice + backend + reason.

---

### 5. Frontend (`client/` PWA) — Unified Picker & Live Price Estimator

All UI strictly uses existing CSS tokens in `client/src/styles/tokens.css` (zero raw hex/rgb, zero inline `style={{}}`, `tabular-nums` for prices).

#### [MODIFY] [client.ts](file:///home/sarakb/projects/clawupload/client/src/api/client.ts)
- Add `VoiceCatalogModel`, `VoiceCatalogPayload`, `EffectiveVoiceInfo`, `VerticalCostEstimate`, `CostLineItem`.
- Add `api.voiceModels(channel?, refresh?)` and `api.pricingEstimate(params)`.
- Replace `xtts_service_url` / `xtts_online` types with `voice?: EffectiveVoiceInfo`.

#### [NEW] `client/src/components/CostBreakdownCard.tsx`
Reusable compact itemized estimator card shared by **Shorts**, **Long**, and **Cinema**:
- Displays every line item (**LLM**, **Images**, **Video**, **Voice/TTS**, **Lip-Sync** when Cinema) with backend badge (`Colab Hub`, `OpenRouter`, `Free CPU`), unit price, quantity, estimated USD, and pricing provenance badge (`live` / `fallback` / `free`).
- Shows deposit fee (`5.5%`), **Estimated 1× total**, optional **With retakes** + hard spend cap meter (Cinema), and **If Colab offline** failover preview when Colab Hub is online.
- Includes a small **Refresh live prices** button (`refresh=1`).

#### [MODIFY] [ConfigScreen.tsx](file:///home/sarakb/projects/clawupload/client/src/screens/ConfigScreen.tsx)
- **Voice & Audio** tab:
  - Live banner showing **Selected Main Engine** → **Active Right Now** (backend badge + reason) + **Refresh OpenRouter models** button (shows `live` vs `curated_fallback` catalog badge).
  - Single grouped `<select>` for `voice.provider`: `<optgroup label="Colab Hub (Free GPU)">`, `<optgroup label="OpenRouter (Paid API)">` (flagged `[OpenRouter · $price]`), `<optgroup label="Free CPU">`.
  - Fallback toggle + OpenRouter-flagged fallback model `<select>` + `voice.openrouter_voice` input (with `<datalist>` presets when returned by OpenRouter discovery).
- **Compute Hub (Colab)** tab: remove duplicate `compute_hub.tts_engine` dropdown and link directly to **Voice & Audio**.

#### [MODIFY] [ProduceScreen.tsx](file:///home/sarakb/projects/clawupload/client/src/screens/ProduceScreen.tsx)
- Render `<CostBreakdownCard />` in the right-rail directly below **Destination Preview**, auto-updating as the user switches `Shorts` / `Long`, edits scene/image counts, or types a script override (`prompt_chars`).

#### [MODIFY] [LaunchEpisodeTab.tsx](file:///home/sarakb/projects/clawupload/client/src/components/cinema/LaunchEpisodeTab.tsx)
- Upgrade the **Cost & Spend Cap** right-rail card to render `<CostBreakdownCard />` with LLM + Voice/TTS + Stills + Video + Lip-Sync lines backed by live OpenRouter pricing (plus existing cap meter & over-cap guard).

#### [MODIFY] [EffectiveModelMap.tsx](file:///home/sarakb/projects/clawupload/client/src/components/EffectiveModelMap.tsx), [HealthScreen.tsx](file:///home/sarakb/projects/clawupload/client/src/screens/HealthScreen.tsx), [StatusScreen.tsx](file:///home/sarakb/projects/clawupload/client/src/screens/StatusScreen.tsx)
- `EffectiveModelMap`: show a **Unit Price** column (`live` / `yaml_fallback` / `free` / `Colab Hub`) on every row + clear `OpenRouter` badge for OpenRouter models.
- `HealthScreen`: replace the 3 Laptop XTTS cards with **Main Voice Selection**, **Active Right Now**, and **Fallback / Pricing Status**.
- `StatusScreen`: show clean effective voice label (`openrouter:inworld/tts-2-flash`, `colab_hub:qwen3_tts`, or `gtts`).

---

### 6. Docs & Governance Sync

#### [MODIFY] [CAPABILITY_PAIRING.md](file:///home/sarakb/projects/clawupload/harness/state/CAPABILITY_PAIRING.md) & [AGENTS.md](file:///home/sarakb/projects/clawupload/AGENTS.md)
- Document the unified 3-tier voice stack (`colab_hub:*` / `openrouter:*` / `gtts`), live OpenRouter pricing discovery (`utils/openrouter_pricing.py`), and removal of local laptop XTTS.

---

## Verification Plan

### Automated Tests (TDD — written before implementation)
1. **[NEW] `tests/test_utils/test_openrouter_pricing.py`**:
   - Mocks `GET /api/v1/models`, `GET /api/v1/videos/models`, and `GET /api/v1/audio/speech/models`.
   - Verifies token/image/video/TTS rate parsing, `"0"` → `free`, `"-1"` → `dynamic_router`, 30-min cache + `force_refresh=True` bypass, and graceful `yaml_fallback` when offline or missing fields.
2. **[NEW] `tests/test_audio/test_openrouter_tts.py`**:
   - Verifies `POST /api/v1/audio/speech` headers/body, MP3 bytes → WAV export, `audio_url` delivery, retry without `speed` on HTTP 400, secret scrubbing, and clean `False` return on 401/402/429/500.
3. **[NEW] `tests/test_audio/test_unified_voice_routing.py`**:
   - Selected `openrouter:<slug>` calls OpenRouter directly (never Colab Hub), falls back to `gTTS` on error.
   - Selected `gtts` calls `gTTS` directly (never Colab Hub or OpenRouter).
   - Selected `colab_hub:<engine>` tries Colab Hub with that exact engine; on offline/fail uses OpenRouter fallback (if ON & key present) else `gTTS`.
   - Legacy normalization (`"xtts"` → `"colab_hub:xtts_v2"`, bare slug → `"openrouter:<slug>"`).
   - `_content_hash` separates `voice_preset` / `openrouter_voice` per character.
   - `dialogue_audio.py` uses one selected main engine across all turns while varying `speaker_wav` / `voice_preset`.
4. **[NEW] `tests/test_control_plane/test_vertical_cost_estimator.py`**:
   - Verifies itemized Shorts, Long, and Movie estimates with live mocked OpenRouter rates, \$0 lines when Colab Hub is online or `gTTS` is selected, `if_colab_offline_usd` calculation, deposit fee math, and `GET /v1/pricing/estimate` API contract.
5. **[MODIFY] Existing tests**: `test_setup_and_config.py`, `test_compute_hub_status.py`, `test_generator_hooks.py`, `test_dialogue_timeline.py`, `test_effective_config_sync.py`.
6. **Verification gates**:
   ```bash
   bash harness/verify.sh
   npm --prefix client run build
   ```
   Confirm Layer 1 (Ruff, MyPy, `client/` TypeScript, all 6 fitness sensors), Layer 2 (all PyTest tests), Layer 3 (CLI smoke), and clean `output/clawupload_studio.db` (zero test pollution).

### Manual Verification
1. Restart `PYTHONPATH=app python -m control_api.main`.
2. **Settings → Voice & Audio**: verify grouped picker shows **Colab Hub**, **OpenRouter** (with live prices), and **gTTS**; click **Refresh OpenRouter models**; switch main engine across all 3 backends and verify the live banner + **Active Compute & Model Map** update immediately with unit prices & provenance badges.
3. **Create Video (`Shorts` / `Long`)**: verify **Estimated Run Cost** updates live as you switch format, adjust scenes/images, or type a script override.
4. **Cinema → Launch Episode**: verify **Cost & Spend Cap** includes **LLM + Voice/TTS** lines alongside Stills, Video, and Lip-Sync from live OpenRouter pricing.
5. **Health & Farmer**: confirm legacy Laptop XTTS cards are gone.
