---
name: ClawUpload Improved Plan (XTTS-Centered + Playlist-Oriented)
overview: Upgrade ClawUpload to an XTTS-first architecture for both Shorts and long-form with scene-level emotional pacing, while preserving RSS-only Shorts topic sourcing and adding strict YouTube playlist/category organization.
todos:
  - id: playlist-profile-routing
    content: Refactor playlist config into explicit routing profiles and wire selectors for type/domain/niche.
    status: completed
  - id: shorts-rss-domain-organization
    content: Keep RSS-only Shorts flow while routing uploads to domain playlist/category with profile metadata.
    status: completed
  - id: long-topic-generator-wiring
    content: Wire long-form topic ideation to topic_generator prompt with philosophy/mind-bending niche defaults.
    status: completed
  - id: dynamic-scene-prompt-emotion
    content: Make scene_visual_prompt template-driven and add scene emotion/pace metadata in scene builder.
    status: completed
  - id: xtts-voice-service
    content: Add XTTS-based voice_generator service for scene-level narration with caching and provider config.
    status: completed
  - id: audio-shaping-pipeline
    content: Implement per-scene audio shaping (pauses, pace, subtle pitch/speed, normalization) before final mix.
    status: completed
  - id: youtube-playlist-category-manager
    content: Add playlist manager and uploader metadata contract to ensure playlist/category assignment for every upload.
    status: completed
  - id: separate-tts-compose
    content: Create docker-compose.tts.yml and document GPU/runtime integration with main stack.
    status: completed
  - id: startup-modes-runbook
    content: Publish final run command matrix and validation checklist for shorts/long/domain/niche/topic modes.
    status: completed
isProject: false
---

# ClawUpload Improved Plan (XTTS-Centered + Playlist-Oriented)

## Decisions Confirmed

- **Voice stack:** XTTS used across both Shorts and long-form.
- **Deployment shape:** separate TTS service (`docker-compose.tts.yml`) for cleaner scaling and GPU dependency isolation.
- **Narration quality approach:** scene-based emotional control + post-processing (pauses/speed/light pitch/normalization), not raw single-pass TTS.
- **Content policy:** Shorts stay RSS-sourced; long-form is philosophy/mind-bending idea driven.

## Target Architecture

```mermaid
flowchart TD
    appStart[AppStart] --> modeSel{PipelineMode}

    modeSel -->|shorts| shortsFeed[RssDomainQueue]
    shortsFeed --> shortScript[ScriptWriterShort]
    shortScript --> shortScenes[SceneBuilderShort]
    shortScenes --> shortVoice[VoiceGeneratorXTTS]
    shortScenes --> shortVisuals[ImageGenerator]
    shortVoice --> shortAudioFx[AudioEmotionPostFx]
    shortVisuals --> shortCompose[ShortComposer]
    shortAudioFx --> shortCompose
    shortCompose --> ytShort[YouTubeUpload]

    modeSel -->|long| topicGen[TopicGeneratorMindBending]
    topicGen --> longScript[ScriptWriterLong]
    longScript --> longScenes[SceneBuilderLongDynamicPrompt]
    longScenes --> longVoice[VoiceGeneratorXTTS]
    longScenes --> longMedia{SceneMediaType}
    longMedia -->|video| silentClips[OpenRouterSilentVideoClips]
    longMedia -->|image| longImages[ImageGenerator]
    longVoice --> longAudioFx[AudioEmotionPostFx]
    silentClips --> longCompose[LongComposer]
    longImages --> longCompose
    longAudioFx --> longCompose
    longCompose --> ytLong[YouTubeUpload]

    ytShort --> playlistRoute[PlaylistAndCategoryRouter]
    ytLong --> playlistRoute
    playlistRoute --> persistMeta[PersistMetadataCache]
```



## Implementation Plan

1. **Playlist/category-first orchestration model**

- Expand `[app/configs/playlists.yaml](/home/sbasnet/projects/clawupload/app/configs/playlists.yaml)` to define canonical routing profiles:
  - `type` (`shorts`/`long`)
  - `domain_or_niche`
  - `youtube_playlist`
  - `category_id`
  - `tags`
  - `style`
  - `pipeline`
- Add helper selectors in `[app/core/config.py](/home/sbasnet/projects/clawupload/app/core/config.py)`:
  - `get_playlists_by_type()`
  - `get_playlist_for_domain()`
  - `get_playlist_for_niche()`

1. **Shorts remain RSS-only, but become domain-routed and organized**

- Keep RSS as source in `[app/pipelines/shorts_pipeline.py](/home/sbasnet/projects/clawupload/app/pipelines/shorts_pipeline.py)`.
- Route each run by article domain -> playlist profile (style/category/tags/playlist assignment).
- Ensure post-upload insertion to target playlist and consistent metadata category.

1. **Long-form topic ideation wired to `topic_generator`**

- Add topic ideation service in `[app/services/content/script_writer.py](/home/sbasnet/projects/clawupload/app/services/content/script_writer.py)` using:
  - `topic_generator.system`
  - `topic_generator.user_template`
  - placeholders `{count}`, `{domain}`, `{duration}`
- Long pipeline (`[app/pipelines/long_video_pipeline.py](/home/sbasnet/projects/clawupload/app/pipelines/long_video_pipeline.py)`) flow:
  - choose niche from long playlist profile (default philosophy/mind-bending)
  - generate topic list
  - select topic by strategy (configurable: first/random/ranked)
  - optional explicit override via env/CLI

1. **Dynamic scene prompt + emotional scene metadata**

- Replace hardcoded scene prompt generation in `[app/services/content/scene_builder.py](/home/sbasnet/projects/clawupload/app/services/content/scene_builder.py)` with template from:
  - `scene_visual_prompt.template` in `[app/configs/prompts.yaml](/home/sbasnet/projects/clawupload/app/configs/prompts.yaml)`
- Add scene-level narrative controls:
  - `emotion` (`calm`, `intense`, `mysterious`, `reflective`)
  - `pace` (`slow`, `medium`, `fast`)
  - optional `pause_ms`
- Map emotion/pace heuristically from scene text and/or style config.

1. **Introduce XTTS voice generator service (core upgrade)**

- Add `[app/services/audio/voice_generator.py](/home/sbasnet/projects/clawupload/app/services/audio/voice_generator.py)`:
  - primary provider: XTTS
  - scene-based synthesis API (per scene text, emotion, pace, speaker reference)
  - cache by content hash to avoid re-synthesizing repeated scenes
- Add config block (e.g. new `voice` section in pipeline config):
  - `provider: xtts`
  - `speaker_wav`
  - `language`
  - `base_speed`
  - emotion/pace multipliers

1. **Audio shaping layer (Option B + C from your guidance)**

- Add post-processing module (new under `[app/services/audio/](/home/sbasnet/projects/clawupload/app/services/audio/)`):
  - pause injection between scenes
  - subtle speed/pitch adjustments per emotion
  - loudness normalization + limiter
- Stitch final narration track from per-scene XTTS outputs, then mix background music with controlled ducking.

1. **Keep long-form hybrid visuals as currently intended**

- Preserve existing long hybrid behavior in `[app/services/video/long_composer.py](/home/sbasnet/projects/clawupload/app/services/video/long_composer.py)`:
  - silent model-generated clips (`generate_audio: false`)
  - generated still images
  - scene-aligned subtitles + final mixed narration
- Maintain strict separation: model clips are silent sources, narration comes from XTTS stack.

1. **YouTube playlist manager + metadata consistency**

- Add playlist manager service in `[app/services/youtube/](/home/sbasnet/projects/clawupload/app/services/youtube/)`:
  - resolve/create playlist by title
  - insert uploaded video into playlist
- Extend uploader metadata contract in `[app/services/youtube/uploader.py](/home/sbasnet/projects/clawupload/app/services/youtube/uploader.py)` to accept profile-driven:
  - `category_id`
  - profile tags
  - title/description templates
- Persist playlist-id cache in output metadata store for faster repeated runs.

1. **Separate TTS deployment stack**

- Add `docker-compose.tts.yml` with XTTS runtime and optional model volume caching.
- Keep main app compose lean (`docker-compose.yml`), communicating with TTS service over internal network API.
- Document GPU requirements and fallback behavior if TTS service unavailable.

1. **Startup modes and operator UX**

- Standardized starts:
  - Shorts all domains (RSS)
  - Shorts by target domain
  - Long by niche (philosophy/mind-bending)
  - Long with explicit topic override
- Align run docs in `[README.md](/home/sbasnet/projects/clawupload/README.md)` and `[docs/OPERATIONS_MANUAL.md](/home/sbasnet/projects/clawupload/docs/OPERATIONS_MANUAL.md)` with exact command matrix and verification steps.

## Suggested Runtime Modes

- **Shorts default:** RSS, domain-routed, XTTS narration, playlist-organized.
- **Long default:** niche-driven topic ideation (`topic_generator`) for philosophy/mind-bending, XTTS emotional narration, hybrid visuals, playlist-organized.
- **Operator override:** explicit `topic` still supported for editorial control.

## Acceptance Criteria

- Shorts topics come only from RSS queue and are uploaded into correct domain playlist/category.
- Long topics come from `topic_generator` by default (niche-driven), unless explicitly overridden.
- `scene_visual_prompt` is template-driven, not hardcoded.
- XTTS narration is generated per scene with emotion/pace metadata and post-processed for cadence.
- All uploads are assigned to configured playlist and category with consistent metadata.
- Separate TTS compose stack starts and operates independently from core pipeline stack.

