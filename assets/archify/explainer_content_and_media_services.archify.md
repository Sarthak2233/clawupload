# How are deterministic media, YouTube, control, and GPU services organized? {#media-ctrl-overview}

All remaining runtime work lives cleanly in focused service packages under `app/services/` plus `app/utils/`. Every package honors downward layering: `cli/control_api/scheduler -> pipelines -> services -> core/utils`.

- `content/`, `media/`, `audio/`, and `video/` (20 modules) render Shorts and Long deterministically.
- `youtube/`, `control_plane/`, `storage/`, `observability/`, and `utils/` (25 modules) handle OAuth, presets, credentials, and tracing.
- `runpod/`, `compute_hub/`, and `studio_media/` (16 modules) abstract ephemeral GPUs, Colab Hub, and OpenRouter.

@answer scope="content · media · audio · video · youtube · control_plane · runpod · compute_hub · studio_media"
@meta locale=en feedback_links=false repo_url="git@github-personal:Sarthak2233/clawupload.git" repo_revision="a9f460ec9e84c4d3c485b84dad8012c1f3de9a83" repo_link_mode=local-only

@source comp_src title="FFmpeg video composer" path=app/services/video/composer.py lines=122:140
@source yt_src title="YouTube uploader" path=app/services/youtube/uploader.py lines=1:18
@source rp_src title="RunPod REST v2 API client" path=app/services/runpod/api_client.py lines=158:176

## Deterministic production packages (`content`, `media`, `audio`, `video`) {#det-pkgs}

@diagram architecture id=cmva-arch source=candidates/content_media_video_audio_services.architecture.json title="Content, Media, Video & Audio Services"

@code id=comp-code source=comp_src language=python

## YouTube, Control Plane, Storage, Observability & Utils {#yt-cp-pkgs}

@diagram architecture id=ytcp-arch source=candidates/youtube_and_control_plane_services.architecture.json title="YouTube, Control Plane, Storage & Utils Services"

@code id=yt-code source=yt_src language=python

## RunPod, Colab Compute Hub & `studio_media` Spine {#rp-hub-pkgs}

@diagram architecture id=rphub-arch source=candidates/runpod_and_compute_hub_modules.architecture.json title="RunPod, Compute Hub & Studio Media Modules"

@code id=rp-code source=rp_src language=python

## Service layering checklist {#svc-checks}

- [ ] Keep imports strictly downward (`architecture_fitness.py`).
- [ ] Route all catalog reads and writes through `services.studio_catalog.api`.
- [ ] Keep `SecretInMailboxError` active on every R2 and Drive job manifest.
- [ ] Mock external APIs (OpenRouter, YouTube, RunPod, R2) explicitly in pytest.
