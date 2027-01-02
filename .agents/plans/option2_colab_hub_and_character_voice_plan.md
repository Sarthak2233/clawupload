# Split Into Two Focused Plans

Per your review, this combined plan has been split cleanly into two independent documents:

1. **[Plan 1 — Colab Compute Hub Infrastructure & Per-Task Routing](file:///home/sarakb/.gemini/antigravity/brain/1a5fcfb2-803b-46a8-94b5-6f541a0df9d4/plan1_colab_compute_hub_and_routing.md)**
   - Fixes all 4 audit bugs (no orphan pending jobs, `env > StudioState > default`, Shorts/Long hooks + no dead XTTS probes, real 8-handler `gpu_hub_worker.ipynb`).
   - Adds **4 simple boolean routing toggles** (`compute_hub.route.{llm,image,video,voice}`), **Free `T4` / `TPU v5e-1` (`defer_to_t4` vs `openrouter`) & Pro `L4` / `A100`** profiles, budget OpenRouter failover, `compute_hub_fitness.py` sensor, `docs/COMPUTE_HUB_GUIDE.md`, and SVGs.
2. **[Plan 2 — Realistic Continuous Cinema: Director-Driven Motion, Auto-Generated Canon & Character Voice-Over (`M8`)](file:///home/sarakb/.gemini/antigravity/brain/1a5fcfb2-803b-46a8-94b5-6f541a0df9d4/plan2_movie_continuity_characters_and_voice_m8.md)**
   - Removes forced Ken Burns zoom from movies (camera motion **only** when the director/cinematography shot plan demands it).
   - Answers overnight Free-T4 movie render math + proves **no manual voice/character/environment uploads are required** (`Qwen3-TTS VoiceDesign`, Character Canon Packs, Location Canon Packs).
   - Ships Phase `M8` multi-speaker dialogue timeline & `dialogue_audio.py` on top of Plan 1.
