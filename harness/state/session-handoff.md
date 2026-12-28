# Harness Transition State

Authoritative roadmap truth: [`phases.json`](phases.json).

## Current Summary (2026-12-28)
- **Control Plane:** FastAPI `control_api` + Vite/React/TS PWA in `client/` (`Home`, `Topics`, `Produce`, `Cinema`, `More` → `Setup`, `Health`, `Config`, `Secrets`, `Connection`) with Compose service mounts for runtime assets (`assets/music`, `temp`, `logs`, `voices`, `client/dist`).
- **Per-Channel Credentials:** `output/channels/<CHANNEL>/` (`client_secrets.json`, `youtube_token.json`, `openrouter.key`) with read fallback to `.env` suffix keys and root token/client files. Dynamic `OPENROUTER_API_KEY` reads across all 5 LLM/media helpers ensure channel switching works in a running API process.
- **Verification Gate (`harness/verify.sh`):** Strictly enforces Ruff, MyPy, `client/` `tsc --noEmit`, all 7 fitness sensors (`architecture`, `token`, `catalog`, `canon_yaml`, `episode_standards`, `pairing`, `client`), pytest (`CLAWUPLOAD_CINEMA_BEAT_STUB=1` isolated via `tests/conftest.py`), and CLI smoke checks.
- **Docs:** Consolidated duplicate `ClawUpload_System_Design copy.md` and `docs/manual.md`; aligned README, Operations Manual, Multi-Channel Guide, First Test, Product Lens, Capability Matrix, Movie Engine, and `PLAN_INDEX.md`.
