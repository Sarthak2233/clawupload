# Harness Transition State

Authoritative roadmap truth: [`phases.json`](phases.json).

## Current Summary (2026-12-29 — branch `colab-compute-hub`)
- **Dual-Budget Compute Policy:** Zero-tunnel **Google Colab Batch Compute Hub** (`MyDrive/ai-compute-hub/` ↔ `./compute_hub` via `rclone`, excluding `models/**`) with **4 simple boolean route toggles** (`compute_hub.route.{llm,image,video,voice}`), **config precedence `non-empty env > StudioState > default`**, and **no orphan pending jobs** (`enqueue_if_offline=False` default).
- **Free vs. Paid Runtimes:** `notebooks/gpu_hub_worker.ipynb` auto-detects `free_t4` (stage-batched VRAM unloading, `SDXL-Lightning`, `qwen3:8b`, **`qwen3_tts` Apache 2.0**), `free_tpu_v5e1` (`llm_batch` only; media follows `tpu_media_policy`: `openrouter` or `defer_to_t4`), `pro_l4` (24 GB), and `pro_a100` (40–80 GB). Background 30s heartbeat thread + `STOP` sentinel + zero `NotImplementedError`.
- **Cinema Realism (`M8` partial):** Zero forced Ken Burns zoom (`zoom_ratio=0.0`, `director_camera_mode=True`; Shorts/Long `0.02` unchanged). Zero-manual-input Character Canon Packs (`portrait.py`), Environment/Location Plates (`locations/<loc>.yaml` + `location_plate.py`), `Qwen3-TTS VoiceDesign` voice seeds (`voice_seed.py`), and `dialogue_audio.py` multi-speaker timeline.
- **Verification Gate (`harness/verify.sh`):** Strictly enforces Ruff, MyPy, `client/` `tsc --noEmit`, all **8** fitness sensors (`architecture`, `token`, `catalog`, `canon_yaml`, `episode_standards`, `pairing`, `compute_hub`, `client`), pytest, and CLI smoke checks.
- **Plain-English Guide:** [`docs/COMPUTE_HUB_GUIDE.md`](../../docs/COMPUTE_HUB_GUIDE.md).
- **Next:** User runs live Colab activation steps (`chown` → `rclone config` → Colab Free `T4` test → verify ComfyUI API templates → flip `AUTO_UNASSIGN=True`).
- **Base commit:** `d63ce67` on `origin/upgraded-control-plane`.
