# Agent routing (custom studio)

ClawUpload is a **custom** content platform: quality comes from the production harness, phases, and minimal owned integrations (**Colab Batch Compute Hub** via zero-tunnel Drive mailbox → **OpenRouter** direct failover + `gTTS` voice fallback, optional direct ComfyUI, Control API + `client/`). Local AI model servers are skipped by default (`COLAB_HUB_SKIP_LOCAL_AI=1`), and coding agents (`colab-mcp`) stay on the developer laptop—never on the VPS. We do **not** adopt third-party marketplace “skills” or parallel product stacks (Sora-style autopilot, viral Shorts packs, etc.) in runtime code.

**Do not** install vendor skill packs into `app/`. Runtime LLM behavior lives in `app/configs/prompts.yaml`. Repo-local agent rules, skills, plans, and hooks live exclusively in `.agents/` for **this codebase only** (TDD, verify, cinema harness)—not as bindings to external services.

| Question | Source of truth |
|----------|-----------------|
| Vertical map (pipelines, reuse, media) | [`docs/ARCHITECTURE.md`](../../docs/ARCHITECTURE.md) |
| Dual-budget Colab hub & routing guide | [`docs/COMPUTE_HUB_GUIDE.md`](../../docs/COMPUTE_HUB_GUIDE.md) |
| What to build next | [`phases.json`](phases.json) |
| Cursor plans vs phases | [`PLAN_INDEX.md`](PLAN_INDEX.md) |
| Director stages, approvals, QC | [`PRODUCTION_HARNESS.md`](PRODUCTION_HARNESS.md) |
| VCE / visual continuity pairing | [`CAPABILITY_PAIRING.md`](CAPABILITY_PAIRING.md) + `product_invariants.visual_continuity` in [`phases.json`](phases.json) |
| Shipped vs partial filmmaking stages | [`docs/STUDIO_CAPABILITY_MATRIX.md`](../../docs/STUDIO_CAPABILITY_MATRIX.md) |
| Operator commands | [`docs/OPERATIONS_MANUAL.md`](../../docs/OPERATIONS_MANUAL.md) |
| Product intent | [`docs/PRODUCT_LENS.md`](../../docs/PRODUCT_LENS.md) |
| Control plane UI contract | [`CONTROL_PLANE_UI.md`](CONTROL_PLANE_UI.md) |

Cinema agent skills (when useful): `cinema-episode-craft`, `cinema-showrunner`, `cinema-continuity`, `studio-catalog-tdd`, `clawupload-tdd`, `verify-pipeline` under `.agents/skills/`.