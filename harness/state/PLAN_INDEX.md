# Cursor plan index (not phase truth)

**Authoritative phase status:** [`phases.json`](phases.json) only.  
**Authoritative cinema/catalog schema:** [`docs/studio_catalog_schema.md`](../../docs/studio_catalog_schema.md).

| Plan file | Role | Agent guidance |
|-----------|------|----------------|
| [`.agents/plans/interactive_archify_docs_plan.md`](../../.agents/plans/interactive_archify_docs_plan.md) | **Completed (Jan 2)** — 30 interactive Archify diagrams, 30 Stories, 9 Explainers, offline hub, `.cursor/` → `.agents/` consolidation, Auto-Doc-Sync rule | Shipped in `0999ae6` (PR #5). |
| [`.agents/plans/channel_scoped_workspace_and_sequel_plan.md`](../../.agents/plans/channel_scoped_workspace_and_sequel_plan.md) | **Completed (Jan 1)** — strict channel-scoped workspaces, `story_mode`, sequel memory (`episode_log.yaml`), Release Gate | Shipped in `a9f460e`. |
| [`.agents/plans/clawupload_landing_page_plan.md`](../../.agents/plans/clawupload_landing_page_plan.md) | **Completed (Jan 1)** — scroll-driven landing page at `/` | Shipped on `runpod-compute-plane`. |
| [`.agents/plans/live_workflow_monitor_and_svg_fix_plan.md`](../../.agents/plans/live_workflow_monitor_and_svg_fix_plan.md) | **Completed (Jan 1)** — live Workflows & LangGraph tracker UI + inline SVG fixes | Shipped on `runpod-compute-plane`. |
| [`.agents/plans/director_critic_reedit_and_cost_gate_plan.md`](../../.agents/plans/director_critic_reedit_and_cost_gate_plan.md) | **Completed (Jan 1)** — 7-node `CinemaReviewLoop`, `$0` CPU patches, `dirty_shots` re-render, provider cost gate | Shipped on `runpod-compute-plane`. |
| [`.agents/plans/runpod_budget_architecture_plan.md`](../../.agents/plans/runpod_budget_architecture_plan.md) | **Completed (Dec 31)** — ephemeral RunPod Spot worker (REST v2), R2 transit, Dead-Man Switch, wallet safety | Shipped on `runpod-compute-plane`. |
| [`.agents/plans/unified_voice_engine_openrouter_plan.md`](../../.agents/plans/unified_voice_engine_openrouter_plan.md) | **Completed (Dec 31)** — unified voice engine (Colab + OpenRouter TTS + gTTS floor), live OpenRouter pricing, local XTTS removal | Shipped in `d4ff83e`. |
| [`.agents/plans/clawupload_brand_redesign_plan.md`](../../.agents/plans/clawupload_brand_redesign_plan.md) | **Completed (Dec 31)** — Espresso/Parchment/Vermilion brand redesign across `client/` | Shipped on `upgraded-control-plane`. |
| [`.agents/plans/plan4_agentic_crew_and_casting_plane.md`](../../.agents/plans/plan4_agentic_crew_and_casting_plane.md) | **Completed (Dec 31)** — `CinemaCrewGraph`, Casting Room (`M10`), `Propose → Confirm → Lock`, plot mandates | Shipped on `runpod-compute-plane`. |
| [`.agents/plans/plan3_all_video_movie_i2v_lipsync_and_cost_cap.md`](../../.agents/plans/plan3_all_video_movie_i2v_lipsync_and_cost_cap.md) | **Completed (Dec 30)** — all-video Cinema I2V, lip-sync routing, cost cap, run tracing | Shipped on `colab-compute-hub` / `runpod-compute-plane`. |
| [`.agents/plans/option2_colab_hub_and_character_voice_plan.md`](../../.agents/plans/option2_colab_hub_and_character_voice_plan.md) | **Split index (Dec 29)** — split into `plan1` + `plan2` below | Reference only. |
| [`.agents/plans/plan2_movie_continuity_characters_and_voice_m8.md`](../../.agents/plans/plan2_movie_continuity_characters_and_voice_m8.md) | **Completed (Dec 29)** — Phase `M8` character voice-over, auto-canon, director-only camera | Shipped. |
| [`.agents/plans/plan1_colab_compute_hub_and_routing.md`](../../.agents/plans/plan1_colab_compute_hub_and_routing.md) | **Completed (Dec 29)** — dual-budget Free `T4`/`TPU v5e-1` & Pro `L4`/`A100` Colab Hub + routing toggles | Shipped. |
| [`.agents/plans/google_colab_compute_hub_report.md`](../../.agents/plans/google_colab_compute_hub_report.md) | **Research report (Dec 28)** — Colab compute hub feasibility & model tiers | Reference only. |
| [`.agents/plans/ui_config_farmer_and_product_plan.md`](../../.agents/plans/ui_config_farmer_and_product_plan.md) | **Completed (Dec 28)** — UI config, Shorts Farmer controls, and product workflows | Shipped. |
| [`.agents/plans/implementation_plan.md`](../../.agents/plans/implementation_plan.md) | **Historical (Dec 28)** — early session implementation plan | Superseded by later plans & `phases.json`. |
| [`docs/COMPUTE_HUB_GUIDE.md`](../../docs/COMPUTE_HUB_GUIDE.md) | **Implemented (Dec 29, `colab-compute-hub`)** — Dual-budget Free `T4`/`TPU v5e-1` & Pro `L4`/`A100` Hub, 4 boolean route toggles, `compute_hub_fitness.py`, and Phase `M8` Character Voice-Over + auto-canon + director-only camera | Live Drive/Colab + `rclone` activation next. |
| [`plans/google_colab_compute_hub_plan.md`](../../plans/google_colab_compute_hub_plan.md) | **Initial Hub Architecture (Dec 28, `colab-compute-hub`)** — Superseded in detail by `COMPUTE_HUB_GUIDE.md` | Keep for architecture context. |
| [`.agents/plans/new_channel_setup_148d00c9.plan.md`](../../.agents/plans/new_channel_setup_148d00c9.plan.md) | **Completed (Dec 28)** — per-channel credential folders (`output/channels/<CHANNEL>/`) + new-channel Setup UI | Implemented; verification & hardening completed in remediation pass. |
| [`.agents/plans/phase_remediation_program_9daa06f0.plan.md`](../../.agents/plans/phase_remediation_program_9daa06f0.plan.md) | **Completed (Dec 27)** — Waves 0–9 remediation + `CONTROL_PLANE_UI.md` | Superseded by `phases.json` status. |
| [`.agents/plans/phase_remediation_program_c407f0d7.plan.md`](../../.agents/plans/phase_remediation_program_c407f0d7.plan.md) | **Historical (Dec 27)** — earlier remediation draft | Superseded by `9daa06f0` + `phases.json`. |
| [`.agents/plans/studio_media_consolidation_9d707f04.plan.md`](../../.agents/plans/studio_media_consolidation_9d707f04.plan.md) | **Completed (Dec 27)** — shared `services/studio_media` OpenRouter backends | Code matches (`734972e`). |
| [`.agents/plans/commit_then_p1_caf10d5c.plan.md`](../../.agents/plans/commit_then_p1_caf10d5c.plan.md) | **Completed (Dec 27)** — P1 `studio topics` CLI + commit plan | Code matches (`d01c4f0`). |
| [`.agents/plans/vce_governance_recalibration_854ce800.plan.md`](../../.agents/plans/vce_governance_recalibration_854ce800.plan.md) | **Completed (Dec 27)** — VCE pairing & governance docs | See `CAPABILITY_PAIRING.md` + `phases.json` M7. |
| [`.agents/plans/vce_unified_client_lock_fb18d851.plan.md`](../../.agents/plans/vce_unified_client_lock_fb18d851.plan.md) | **Completed (Dec 27)** — lock `client/` PWA stack | See `CONTROL_PLANE_UI.md`. |
| [`.agents/plans/movie_universe_engine_b0b25096.plan.md`](../../.agents/plans/movie_universe_engine_b0b25096.plan.md) | Long-form **spec** for M0–M5 scope | YAML todos may read `completed`; treat `phases.json` `acceptance_*` as truth. |
| [`.agents/plans/studio_catalog_simplified_701e8209.plan.md`](../../.agents/plans/studio_catalog_simplified_701e8209.plan.md) | **Historical** replan for `studio_catalog` layout | S1 done in repo; M3–M5 completion tracked in `phases.json`. |
| [`.agents/plans/catalog_import_cleanup_dfebffee.plan.md`](../../.agents/plans/catalog_import_cleanup_dfebffee.plan.md) | **Complete** — single `services.studio_catalog.api` import | Safe to ignore implementation steps; code matches. |
| [`.agents/plans/byok_omni_settings_d9aee07a.plan.md`](../../.agents/plans/byok_omni_settings_d9aee07a.plan.md) | **Superseded (Dec 28)** — Omni append-only secrets design | Removed in favor of the single per-channel folder store (`output/channels/<CHANNEL>/` + `env.json`). |
| [`.agents/plans/long_16x9_no_subs_dc2674fe.plan.md`](../../.agents/plans/long_16x9_no_subs_dc2674fe.plan.md) | **Complete (Jul 29)** — long 16:9 no-burn + auto title | Shipped. |
| [`.agents/plans/phases_sync_integrations_a38bcbae.plan.md`](../../.agents/plans/phases_sync_integrations_a38bcbae.plan.md) | **Historical (Jul 29)** — early phases sync | Superseded by `phases.json`. |
| [`.agents/plans/clawupload_improved_plan_(xtts-centered_+_playlist-oriented)_8335e5e7.plan.md`](../../.agents/plans/clawupload_improved_plan_(xtts-centered_+_playlist-oriented)_8335e5e7.plan.md) | **Historical (Jul 29)** — v2 XTTS + playlist architecture | Shipped baseline. |

| Doc | Role |
|-----|------|
| [`docs/PRODUCT_LENS.md`](../../docs/PRODUCT_LENS.md) | Vision: one instruction, harness, checkpoints |
| [`docs/STUDIO_CAPABILITY_MATRIX.md`](../../docs/STUDIO_CAPABILITY_MATRIX.md) | Filmmaking stage × shipped/partial |
| [`harness/state/PRODUCTION_HARNESS.md`](PRODUCTION_HARNESS.md) | Director stages, router, repair |
| [`harness/state/AGENT_ROUTING.md`](AGENT_ROUTING.md) | Custom studio; agent doc precedence (no vendor skill registry) |
| [`client/`](../../client/) | Unified control-plane PWA (`product_invariants.control_plane_ui`) |
| [`CONTROL_PLANE_UI.md`](CONTROL_PLANE_UI.md) | Studio remote IA, screen contracts, complementary widgets |

Locked UI: single Vite+React+TS app in `client/` over Tailscale; `docs/control_api_universe_ui.html` is deprecated.

**Agent skill routing (cinema):** `cinema-episode-craft`, `cinema-showrunner`, `cinema-continuity`, `studio-catalog-tdd`, `verify-pipeline`.

When docs disagree, resolve in this order:

1. `harness/state/phases.json` (`status`, `acceptance_met`, `acceptance_remaining`)
2. `docs/PRODUCT_LENS.md` + `docs/movie_engine.md`
3. `docs/OPERATIONS_MANUAL.md` (operator commands)
4. Cursor plan markdown (design notes only)
