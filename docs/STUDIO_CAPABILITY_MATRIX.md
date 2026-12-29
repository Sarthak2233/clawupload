# Studio capability matrix

Filmmaking stage × **observed** repo state (see [`movie_engine.md`](movie_engine.md) and [`COMPUTE_HUB_GUIDE.md`](COMPUTE_HUB_GUIDE.md)). Reflects M6 production harness, M7 VCE pairing, M8 Character Voice-Over/Auto-Canon, and dual-budget Colab Compute Hub.

| Stage | Publish (Shorts/Long) | Cinema (Movie) | Harness / Hub |
|-------|---------------------|----------------|--------------|
| **Creative direction** | Channel/niche/topic | Universe bible, premise, `style_prefix` | `compile_creative_brief` → `ProductionSpec` |
| **Screenwriting** | `script_short_idea`, `script_long` + `llm_hook` | `cinema_beat_sheet` (`dialogue[]`, `location_id`) | GPU Ollama / TPU v5e-1 → budget OpenRouter |
| **Storyboarding** | Scene builder | `build_shot_list` (director-explicit `camera_movement`) | Static by default; motion only when requested |
| **Cinematography** | `scene_visual_prompt` template | `cinema_cinematography` + `zoom_ratio=0.0` | `director_camera_mode=True` in `composer.py` |
| **Character & location canon** | N/A | `portrait.py` canon packs + `locations/<loc>.yaml` plates | Zero manual uploads required (refs staged to `inputs/`) |
| **Scene production** | `image_generator` / `openrouter_video_generator` | `studio_media` (`colab_hub` / `openrouter` / `comfyui`) | Boolean `compute_hub.route.*` toggles |
| **Sound design** | `tts_batch` (`Qwen3-TTS` Apache 2.0) / `gTTS` | `voice_seed.py` + `dialogue_audio.py` (`M8`) | Speaker-hashed cache, turn pauses, BGM overlay |
| **Editing / grading** | `composer.create_video` (zoom `0.02`) | `movie_assembler.py` (`zoom_ratio=0.0`) | Zero forced zoom on movies |
| **QC / evaluation** | Checkpoint stages | Continuity pass/fail | `qc_report.json`, 8 fitness sensors |
| **Checkpoint / resume** | Rich shorts/long resume | `movie resume` / Drive per-job resume | `PipelineCheckpoint` + `approvals.json` stages |
| **Human UX** | CLI flags + PWA | `--review-only`, `screenplay.md`, Canon/Voice/Location UI | Health card shows profile, routes, capabilities, `writable` |
