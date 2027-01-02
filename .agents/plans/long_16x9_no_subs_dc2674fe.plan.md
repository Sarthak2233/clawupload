---
name: Long 16x9 No Subs
overview: Switch long-form to cinematic 16:9 (1920×1080), disable burned-in subtitles for long only, and auto-generate YouTube titles from the script so uploads are not stuck with weak CLI topics like "What If ?" — Shorts stay 9:16 with captions.
todos:
  - id: config-long-169
    content: "Update long_idea in pipelines.yaml to 16:9 / 1920x1080 and burn_subtitles: false"
    status: completed
  - id: composer-fit-no-subs
    content: Refactor long_composer to use config resolution and skip burned-in captions when burn_subtitles is false
    status: completed
  - id: prompts-landscape
    content: Switch long image/video prompt wording to horizontal 16:9; keep Shorts vertical
    status: completed
  - id: long-auto-title
    content: Add OpenRouter long YouTube title generator; wire into long upload metadata with template fallback
    status: completed
  - id: tests-long-aspect
    content: "TDD: long composer aspect + no-subtitle behavior + auto-title helper"
    status: completed
  - id: ops-note-verify
    content: Short ops note + harness/verify.sh
    status: completed
isProject: false
---

# tLong-form 16:9 + no burned-in subtitles + auto YouTube title

## Problem

Long videos are composed as **vertical 9:16 (1080×1920)**. On a TV/laptop that shows as a thin center strip with black bars (or aggressive crop). Burned-in white captions are also hard-coded into the frame even though YouTube can add captions.

Upload titles for long currently come only from `[build_upload_metadata](app/services/youtube/uploader.py)` + playlist `title_template` (e.g. `{topic} | Mind Bending Ideas`). When `--topic` is thin (`What IF?`), YouTube gets a weak/missing-feeling title instead of a proper documentary headline.

## Locked decisions

- **Long-form aspect:** **16:9 at 1920×1080** (standard cinematic / YouTube long / TV / laptop). Shorts remain **9:16**.
- **Subtitles:** **No burned-in TextClips for long only**. Shorts keep existing captions.
- **Titles (long only):** **Auto-generate** a YouTube title from the finished script (+ topic/niche context) via OpenRouter before upload. Fall back to existing `{topic} | …` template if generation fails.
- **Scope:** Long pipeline config + composer + generation prompts/clip aspect + long title helper. Do not change Shorts RSS vertical pipeline or Shorts title behavior.

```mermaid
flowchart LR
  cfg[pipelines.yaml_long_idea]
  prompts[landscape_image_prompts]
  clips[openrouter_clips_16x9]
  composer[long_composer_1920x1080]
  titleGen[auto_youtube_title]
  out[long.mp4_no_burned_subs]
  yt[YouTube_upload]
  cfg --> composer
  prompts --> composer
  clips --> composer
  composer --> out
  out --> titleGen --> yt
```



## Code changes

### 1. Config — `[app/configs/pipelines.yaml](app/configs/pipelines.yaml)`

Under `long_idea`:

- `resolution: [1920, 1080]`
- `video_aspect_ratio: "16:9"`
- `video_resolution: 720p` (cost-conscious clip generation; frame still composed to 1920×1080)
- `burn_subtitles: false` (new flag; Shorts omit / leave default true via absence)

### 2. Composer — `[app/services/video/long_composer.py](app/services/video/long_composer.py)`

Today hardcodes vertical crop:

```43:61:app/services/video/long_composer.py
        .resize(height=1920)
        .crop(x_center=540, width=1080, height=1920)
...
    return clip.resize(height=1920).crop(x_center=540, width=1080, height=1920).set_duration(duration)
```

- Read target size from `video_config["resolution"]` (fallback `[1920, 1080]` for long).
- Fit media with **cover** then center-crop to exact frame (no side pillars in the delivered file).
- Skip `build_timed_captions` / `create_positioned_textclip` when `cfg.get("burn_subtitles", False)` is false.
- Final composite = video + audio only when subtitles off.

### 3. Generation prompts / API aspect

- `[app/services/video/openrouter_video_generator.py](app/services/video/openrouter_video_generator.py)`: already reads `video_aspect_ratio` — YAML `16:9` drives clips.
- Landscape still prompts for long: update “Vertical 9:16” → “Horizontal 16:9 cinematic widescreen” in `[scene_builder.py](app/services/content/scene_builder.py)`, `[image_prompts.py](app/services/media/image_prompts.py)`, `[prompts.yaml](app/configs/prompts.yaml)` where long/documentary stills are described. Keep Shorts prompts vertical.
- Fallback placeholders: long-specific 1920×1080 when used by long composer.

### 4. Auto YouTube title (long only) — NEW

**Today:** `[build_upload_metadata](app/services/youtube/uploader.py)` formats `title_template` with raw `topic` (capped ~80 chars). Long playlists use e.g. `"{topic} | Mind Bending Ideas"`.

**Add:**

- Helper in content services (e.g. `generate_long_youtube_title(script, topic, niche=None) -> str`) using OpenRouter chat (same pattern as script writer; mock in tests).
- Prompt rules: click-worthy documentary title; **≤100 characters** (YouTube limit); no hashtags spam; no quotes/markdown; grounded in script.
- Wire in `[long_video_pipeline.py](app/pipelines/long_video_pipeline.py)` before upload: generate title → pass into metadata (extend `build_upload_metadata` with optional `title_override=`, or long-specific builder).
- Optional polish: if template still has `{topic}`, substitute the **generated** title (or use generated title as the full YouTube title and append playlist branding only when it fits the 100-char budget).
- **Fallback:** on API failure, keep current `title_template.format(topic=…)`.
- Shorts pipeline unchanged.

### 5. Tests (TDD)

- Long composer: `burn_subtitles: false` skips caption helpers; frame size 1920×1080 from config.
- Auto-title: returns cleaned ≤100-char string; on mock failure, upload path uses template fallback.
- Do not break Shorts subtitle/title tests.

### 6. Ops note

- Document: long = 16:9, no burned subs, auto YouTube title from script; shorts = 9:16 with captions.
- **Re-render required** for aspect/subs: clear long checkpoint + long temp assets and run a fresh long pipeline. Title fix applies on the next upload (resume-with-uploaded will not rewrite an already-uploaded title unless you clear `uploaded` / re-upload).

## Out of scope

- Uploading YouTube caption tracks (SRT) automatically.
- Changing Shorts aspect, captions, or Shorts titles.
- True 2.39:1 cinemascope.
- Editing titles of already-uploaded videos via YouTube API.

## Verify

Run `bash harness/verify.sh` before finishing.