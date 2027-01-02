# How does ClawUpload turn one idea into a published video? {#clawupload-overview}

ClawUpload separates cheap planning on a CPU host from expensive media rendering on an optional Spot GPU. Text LLMs, casting, and critique run while the GPU stays off.

- One Control API coordinates the React PWA, CLI, and scheduled Shorts Farmer.
- One routing preset (`budget_batch_runpod`) decides where all 8 task types run.
- Per-channel credentials (`0600`) stay strictly on the host and out of GPU manifests.
- Local FFmpeg stitches the final MP4 and applies `$0` surgical Cinema edits.

@answer scope="Platform overview · CPU host + RunPod Spot GPU · offline docs"
@meta locale=en feedback_links=false repo_url="git@github-personal:Sarthak2233/clawupload.git" repo_revision="a9f460ec9e84c4d3c485b84dad8012c1f3de9a83" repo_link_mode=local-only

@source routing_presets title="Canonical routing presets" path=app/services/control_plane/routing_presets.py lines=121:141
@source require_bearer title="Control API bearer auth guard" path=app/control_api/main.py lines=40:55
@source env_iso title="Per-channel subprocess env isolation" path=app/services/storage/channel_credentials.py lines=426:444

## What connects the UI, pipelines, and GPUs? {#sys-map}

@diagram architecture id=overview-arch source=candidates/system_overview.architecture.json title="ClawUpload System Architecture Overview"

@steps id=overview-steps
| entry | React PWA | You open the landing page at `/` or the 12-screen Control Plane at `/app/` over private Tailscale. | overview-arch | pwa |
| guard | Bearer & Env Guard | `require_bearer()` blocks unauthenticated `/v1/*` requests with HTTP `401`. | overview-arch | auth |
| route | Routing Presets | `compile_effective_routing()` resolves all 8 tasks from one source of truth. | overview-arch | routing |
| pipes | 3 Pipelines | Shorts and Long stay deterministic; Cinema runs two checkpointed LangGraph graphs. | overview-arch | pipelines |
| gpu | RunPod Ephemeral | Spot GPU boots with `volumeInGb=0`, runs the batch from R2, and self-deletes via `DELETE /v2/pods/{id}`. | overview-arch | runpod |

@code id=auth-code source=require_bearer language=python

## Which setting wins when layers conflict? {#precedence}

@diagram architecture id=ctrl-arch source=candidates/control_plane_and_state.architecture.json title="Unified Control Plane, Routing & Secret Precedence"

| Priority | Source | What it controls |
| --- | --- | --- |
| 1 (Highest) | Environment variable | Emergency or CI override; always wins. {good:Wins} |
| 2 | Channel profile | Per-channel overrides inside `output/channels/<CH>/`. |
| 3 | Active preset | `budget_batch_runpod` or one of 3 other presets. |
| 4 (Lowest) | YAML default | Baseline inside `app/configs/*.yaml`. |

@code id=preset-code source=routing_presets language=python

## How does one request cross the API to a worker? {#req-seq}

@diagram sequence id=req-flow source=candidates/backend_request_sequence.sequence.json title="End-to-End Backend Request & Isolated Worker Lifecycle"

@steps id=req-steps
| req-ui | Studio PWA | Sends a Bearer-authenticated request scoped to the selected YouTube channel. | req-flow | ui |
| req-guard | Auth & Owner | Enforces HTTP `401` on bad tokens and HTTP `403` on cross-channel access. | req-flow | guard |
| req-worker | Pipeline Worker | Runs in a subprocess built by `build_channel_process_env()` so keys never leak. | req-flow | worker |
| req-store | Trace & DB | Writes secret-free JSONL events to `output/traces/` and updates `clawupload_studio.db`. | req-flow | store |

@code id=env-code source=env_iso language=python

## Quick verification checklist {#checks}

- [ ] Confirm `OPENROUTER_API_KEY` stays off RunPod and R2 manifests.
- [ ] Confirm `budget_batch_runpod` routes `llm` and `critic` to OpenRouter.
- [ ] Confirm every `/v1/*` call returns `401` without a Bearer token.
- [ ] Confirm `output/clawupload_studio.db` stays clean after pytest.
