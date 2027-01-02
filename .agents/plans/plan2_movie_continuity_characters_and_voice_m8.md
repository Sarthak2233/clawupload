# Plan 2 of 2: Realistic Continuous Cinema — Director-Driven Motion, Auto-Generated Canon & Character Voice-Over (`M8`)

> **Status:** Split Draft for Approval — builds cleanly **on top of [Plan 1](file:///home/sarakb/.gemini/antigravity/brain/1a5fcfb2-803b-46a8-94b5-6f541a0df9d4/plan1_colab_compute_hub_and_routing.md)** (reuses Plan 1’s `tts_batch`, `comfy_still`, `comfy_clip`, `inputs/` staging, and boolean `route.*` flags).  
> **Track:** `cinema_studio` (new Phase **`M8`** + `M3`/`M6`/`M7` continuity hardening). Zero-touch preserved on Shorts/Long!  
> **Risk Tier:** `moderate`.

---

## Direct Answers to Your Questions First

### 1. *“If I wait overnight on Free Colab T4, can I render a decent-length movie?”*

**Honest math:** Free Colab T4 is **not guaranteed** to stay alive continuously overnight (60–90 min idle drop, ~12h max, dynamic quota), and Turing lacks native BF16 acceleration:

| Movie Style | 3.5-min Teaser (`movie_9x16`, ~24 shots) | 11-min Episode (`movie_16x9`, ~40 shots) | Realistic on Free T4? |
| :--- | :--- | :--- | :--- |
| **All-video clips** (every 5s shot generated via `LTX-2B` @ 5–15 min/clip) | ~42 clips → **3.5 – 10.5 hrs** | ~132 clips → **11 – 33+ hrs** | **No** (risks disconnects; use `L4`/`A100` or OpenRouter Flash video) |
| **All-video clips** via `Wan 2.1 1.3B` (@ 10–30 min/clip) | **7 – 21 hrs** | **22 – 66+ hrs** | **No** |
| **Hybrid Cinema** *(recommended: ~25–30% director-chosen hero motion clips + ~70–75% continuous-styled steady plates + character voice-over)* | ~8–10 hero clips + ~14 stills → **~1.5 – 3 hrs** | ~10–12 hero clips + ~28 stills → **~2 – 4 hrs** | **Yes** (1–2 resumable sessions — every finished shot saves atomically in Drive `outputs/`!) |

**Takeaway:** Because Drive saves every completed shot individually, a disconnect **never** loses finished work — resuming picks up at the next missing shot.

### 2. *“Do I need to manually upload voice samples, character models, or environment models?”*

**NO — all three can be generated and locked purely from text inside ClawUpload.** Manual uploads stay **strictly optional** (e.g., if you want to clone your own real voice or upload hand-drawn concept art):

| Canon Asset | Zero-Manual-Input Generation (Default) | Stored & Locked For Continuity | Manual Upload? |
| :--- | :--- | :--- | :--- |
| **Character Voice** | Describe the voice in text (`"calm 35-year-old detective, warm low baritone, slight rasp"`). **`Qwen3-TTS VoiceDesign` (Apache 2.0)** generates **one canonical 5s seed WAV** (zero recording needed!), OR pick a built-in **`Kokoro-82M`** preset voice ID. | `universes/<id>/characters/voices/<char>.wav` → cloned on every line across every episode! | Optional |
| **Character Visual Model** | Upgrade existing [portrait.py](file:///home/sarakb/projects/clawupload/app/services/universe/portrait.py) into **Character Canon Packs** (front portrait, 3/4, profile, outfit variants) generated from `immutable_traits` + `outfits` + `universe.style_prefix`. | `universes/<id>/characters/refs/<char>/*.png` → attached to every shot via `reference_images[]`! *(Paid `A100` LoRA optional later.)* | Optional |
| **Environment / Location Model** | New **`locations/<loc>.yaml`** with architectural traits, lighting mood, time-of-day variants → auto-generated **establishing plate(s)**. | `universes/<id>/locations/refs/<loc>.png` → attached alongside character refs for every shot set in that location! | Optional |

---

## Goal Description

Eliminate the artificial "slideshow with forced zoom" look in ClawUpload movies and make the **Production Harness** genuinely cinematic, continuous, and self-contained:

1. **Zero forced effects in movies (Director-driven camera only):**
   - Today [composer.py](file:///home/sarakb/projects/clawupload/app/services/video/composer.py#L82-L88) **always** runs `zoom_in_effect(clip, zoom_ratio=0.02)` on every still image — even when `shot_list.json` asks for `"static"`.
   - Fix **movies only** (Shorts/Long stay identical at `0.02`!): default `movie_assembler.py` to `zoom_ratio = 0.0` (rock-steady frame), and apply subtle motion (`push_in`, `pull_back`, `pan_left`, `pan_right`) or generate a motion clip **only when the director/cinematography shot plan (`shot_list.json`) explicitly requests it**.
2. **Zero-manual-input Character, Environment & Voice Canon:**
   - Auto-generate multi-angle **Character Canon Packs** (extending `portrait.py`), **Environment / Location Canon Packs** (`locations/<loc>.yaml`), and **Character Voice Seeds** (`voice_profile` text → `Qwen3-TTS VoiceDesign` WAV or `Kokoro-82M` preset).
3. **Phase `M8` — Multi-Speaker Character Voice-Over & Dialogue Timeline:**
   - Optional backward-compatible `dialogue[]` turns in `beat_sheet_schema.py` + `prompts.yaml`.
   - Colab-hub-aware `resolve_voice_plan()` (`multi_tts_hub` → `multi_xtts` → `narrator_gtts`).
   - `services/cinema/dialogue_audio.py` stitching character turns with natural inter-turn pauses (250–450 ms) and optional mood BGM ducking.
   - Cinema UI & CLI controls for creating/previewing character voices, canon refs, and locations.
4. **Strong Harness Discipline (Cheap Models + Great References & Prompts):**
   - Every shot prompt passed to either Colab **or** cheap OpenRouter models automatically bundles: `style_prefix` + character immutable traits + outfit + location traits + attached `character_refs[]` + `location_refs[]` + explicit `camera_movement` + `lighting` + previous-shot continuity context!

---

## Architecture Diagram (Plan 2 — Cinema Canon & `M8` Dialogue Flow)

```mermaid
flowchart TD
    subgraph Canon["Auto-Generated Universe Canon (Zero Manual Uploads Required)"]
        Bible["universe.yaml (style_prefix, aspect)"] --> CharGen["Character Canon Pack (traits + outfits -> front/3-4/full refs)"]
        Bible --> LocGen["Location Canon Pack (locations/<loc>.yaml -> establishing plate)"]
        Bible --> VoiceGen["Voice Seed (voice_profile text -> Qwen3-TTS VoiceDesign WAV or Kokoro ID)"]
    end

    subgraph Harness["ProductionDirector & Shot Planning"]
        Brief["Episode Brief"] --> Beat["beat_sheet.json (narration + optional dialogue[] + location_id)"]
        Beat --> Shot["shot_list.json (camera_movement: static | push_in | pull_back | pan | clip)"]
        CharGen --> Pack["Per-Shot Conditioning Pack (refs + traits + prev-shot anchor)"]
        LocGen --> Pack
        Shot --> Pack
    end

    subgraph Render["Director-Driven Render (No Forced Effects)"]
        Pack --> Visuals["Plan 1 studio_media (Colab Hub or OpenRouter Budget)"]
        VoiceGen --> VPlan["resolve_voice_plan()"]
        Beat --> VPlan
        VPlan -->|"multi_tts_hub / multi_xtts"| Synth["Plan 1 tts_batch (speaker-hashed cache)"]
        VPlan -->|"fallback"| Narr["narrator_gtts / kokoro narrator"]
        Synth --> Mix["dialogue_audio.py (turn pauses + BGM ducking)"]
        Narr --> Mix
        Visuals --> Asm["movie_assembler.py (default zoom_ratio=0.0; motion ONLY if shot demands)"]
        Mix --> Asm
        Asm --> Final["final.mp4"]
    end
```

---

## Proposed Changes

### 1. Director-Driven Camera Motion (Zero Forced Effects in Movies)
- **[MODIFY] [composer.py](file:///home/sarakb/projects/clawupload/app/services/video/composer.py):**
  - Keep Shorts/Long default completely unchanged (`zoom_ratio = style_cfg.get("zoom_ratio", 0.02)`).
  - Add safe opt-in: when `zoom_ratio <= 0`, skip `zoom_in_effect()` completely (zero CPU resize distortion, rock-steady cinema frame!).
  - Honor optional per-scene `getattr(scene, "camera_movement", None)` **only** when `style_cfg.get("director_camera_mode") is True` (set exclusively by `movie_assembler.py`):
    - `"static"` / `None` → pure still frame (no zoom, no pan)
    - `"push_in"` → subtle `zoom_in_effect(zoom_ratio=0.015)`
    - `"pull_back"` → subtle zoom-out helper in `effects.py`
    - `"pan_left"` / `"pan_right"` → subtle horizontal pan helper in `effects.py`
- **[MODIFY] [effects.py](file:///home/sarakb/projects/clawupload/app/services/video/effects.py):** Add clean `zoom_out_effect()` and `pan_effect()` helpers (used only when `director_camera_mode=True`).
- **[MODIFY] [movie_assembler.py](file:///home/sarakb/projects/clawupload/app/services/cinema/movie_assembler.py):** Pass `style_cfg={"zoom_ratio": 0.0, "director_camera_mode": True}` into `create_video()` and carry `camera_movement` from `shot_list.json` onto each `Scene`.
- **[MODIFY] [scene_builder.py](file:///home/sarakb/projects/clawupload/app/services/content/scene_builder.py):** Wait — **do NOT break `scene_builder` contracts!** Pass optional `camera_movements: dict[int, str] | None = None` into `create_video()` instead of modifying `Scene` fields required by Shorts/Long! *(Cleaner zero-touch compliance.)*

### 2. Zero-Manual-Input Character, Environment & Voice Canon
- **[MODIFY] [schema.py](file:///home/sarakb/projects/clawupload/app/services/universe/schema.py) & [registry.py](file:///home/sarakb/projects/clawupload/app/services/universe/registry.py):**
  - Add optional fields to `CharacterSheet`:
    - `voice_profile: str = ""` *(text prompt for `Qwen3-TTS VoiceDesign`, e.g., `"warm low baritone, measured pace"`)*
    - `voice_engine: str = "qwen3_tts"` *(`"qwen3_tts" | "kokoro" | "xtts_v2"`)*
    - `voice_preset: str | None = None` *(e.g. Kokoro built-in voice ID)*
  - Add **`LocationSheet`** dataclass + CRUD (`init_location`, `load_location`, `list_locations`, `add_location_reference`) backed by `universes/<id>/locations/<loc>.yaml` (`display_name`, `environment_traits`, `lighting_default`, `time_of_day_variants`, `reference_images[]`).
- **[MODIFY] [portrait.py](file:///home/sarakb/projects/clawupload/app/services/universe/portrait.py):**
  - Add `generate_character_canon_pack(universe_id, char_id, *, views=("front", "three_quarter", "full_body"))` reusing Plan 1's `resolve_visual_backend()` (Colab Hub or OpenRouter budget failover!) + optional outfit variant plates.
  - Keep existing `generate_character_portrait()` backward-compatible.
- **[NEW] `app/services/universe/location_plate.py`:** Auto-generates canonical environment/location establishing plates from `environment_traits` + `lighting_default` + `universe.style_prefix` → `universes/<id>/locations/refs/<loc>.png`.
- **[NEW] `app/services/universe/voice_seed.py`:** Auto-generates canonical 5s character voice seed WAVs from `voice_profile` via Plan 1's Colab Hub (`task_type="tts_voice_design"` using `Qwen3-TTS VoiceDesign`, Apache 2.0) — zero manual recording required! Saves to `universes/<id>/characters/voices/<char>.wav` and records `speaker_wav` on the character sheet. *(Manual `.wav` upload supported as an optional override.)*
- **[MODIFY] [movie_assembler.py](file:///home/sarakb/projects/clawupload/app/services/cinema/movie_assembler.py) & [director.py](file:///home/sarakb/projects/clawupload/app/services/production_harness/director.py):** Pass **both** `character_refs` **and** `location_refs` (plus `location` traits & previous-shot continuity anchor text) into every `generate_still` / `generate_clip` call.

### 3. Phase `M8` — Multi-Speaker Character Dialogue Timeline
- **[MODIFY] [beat_sheet_schema.py](file:///home/sarakb/projects/clawupload/app/services/cinema/beat_sheet_schema.py) & [prompts.yaml](file:///home/sarakb/projects/clawupload/app/configs/prompts.yaml):**
  - Add **optional, backward-compatible** per-scene keys:
    - `location_id` (maps to `locations/<loc>.yaml`)
    - `dialogue`: list of `{speaker, text, emotion, pace}` turns (when absent, existing `narration` still works!)
    - Explicit `camera_movement` guidance: prefer `"static"` for dialogue/dramatic beats; request `"push_in"` / `"pull_back"` / `"pan"` / `"video"` **only** when story emotion demands it!
- **[MODIFY] [voice_fallback_resolver.py](file:///home/sarakb/projects/clawupload/app/services/universe/voice_fallback_resolver.py):**
  - Support **`multi_tts_hub`** (Colab Hub online + `tts_batch`-capable + characters have `speaker_wav` or Kokoro preset), **`multi_xtts`** (local XTTS when `skip_local_ai=0`), and **`narrator_gtts`** fallback.
- **[NEW] `app/services/cinema/dialogue_audio.py`:**
  - Synthesizes each turn via `voice_generator.generate_scene_voice()` (speaker-hashed cache!), stitches turns with natural inter-turn pauses (default 300ms within scene, 550ms across scene cuts), aligns exact `scene_offsets` / `scene_durations`, and optionally ducks mood BGM underneath dialogue!
- **[MODIFY] [movie_assembler.py](file:///home/sarakb/projects/clawupload/app/services/cinema/movie_assembler.py):** Use `dialogue_audio.py` when `assembly_mode == "dialogue_movie"` and scenes carry `dialogue[]`; fall back seamlessly to narrator mode otherwise.

### 4. CLI, Control API, PWA UI, Governance & Diagrams
- **CLI ([app/cli/main.py](file:///home/sarakb/projects/clawupload/app/cli/main.py)):** `universe location add|list`, `universe character canon-pack`, `universe character voice-generate` (from `voice_profile` text!).
- **Control API & PWA (`client/` Cinema screen):** Routes & simple UI cards to create/generate **Character Canon Packs**, **Environment Plates**, and **Character Voice Seeds** (plus optional manual WAV/image upload and audio preview).
- **Governance & Harness:**
  - [phases.json](file:///home/sarakb/projects/clawupload/harness/state/phases.json): add **`product_invariants.movie_voice`**, **`product_invariants.movie_camera`** (`default_zoom_ratio: 0.0`, `motion_policy: "director_explicit_only"`), and **Phase `M8`** (`depends_on: ["M3", "M7"]`), cross-linked from `M3.acceptance_remaining`.
  - [AGENTS.md](file:///home/sarakb/projects/clawupload/AGENTS.md), [PRODUCTION_HARNESS.md](file:///home/sarakb/projects/clawupload/harness/state/PRODUCTION_HARNESS.md), [CAPABILITY_PAIRING.md](file:///home/sarakb/projects/clawupload/harness/state/CAPABILITY_PAIRING.md), [movie_engine.md](file:///home/sarakb/projects/clawupload/docs/movie_engine.md), [STUDIO_CAPABILITY_MATRIX.md](file:///home/sarakb/projects/clawupload/docs/STUDIO_CAPABILITY_MATRIX.md).
  - [sync_diagrams.py](file:///home/sarakb/projects/clawupload/scripts/sync_diagrams.py): update `movie_pipeline_flow.svg` (showing Character/Location/Voice Canon + Director Camera Policy + `M8` Multi-Speaker Dialogue Timeline).

---

## Verification Plan

1. **Director camera tests:** `zoom_ratio=0.0` skips `zoom_in_effect()` completely; `director_camera_mode=True` keeps `"static"` shots pixel-identical frame-to-frame; Shorts/Long default (`0.02`) unchanged.
2. **Canon tests:** `LocationSheet` YAML CRUD, `generate_character_canon_pack()`, `generate_location_plate()`, `generate_voice_seed()` (mocked `tts_voice_design` backend) + optional manual override.
3. **Dialogue & `M8` tests:** `beat_sheet_schema` accepts both legacy `narration` and `dialogue[]` + `location_id`; `resolve_voice_plan()` returns `multi_tts_hub` when Colab GPU hub online, `narrator_gtts` when offline/TPU; `dialogue_audio.py` stitches distinct speaker WAVs with exact pause timings and BGM ducking.
4. **Full gate:** `bash harness/verify.sh` + `python3 scripts/sync_diagrams.py` + `cd client && npm run build` + visual check of `movie_pipeline_flow.svg`.
