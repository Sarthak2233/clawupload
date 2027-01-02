# How does ClawUpload keep GPU, model, and voice costs predictable? {#compute-overview}

Default preset `budget_batch_runpod` keeps cheap text LLMs and critique on OpenRouter while the GPU stays off (`$0/hr`). Heavy media batches run on ephemeral RunPod Spot GPUs that force `volumeInGb=0` and delete themselves on drain.

- RunPod targets REST API v2 only and terminates via `DELETE /v2/pods/{id}`.
- `stop_pod()` intentionally raises `ValueError` for ephemeral pods.
- Cloudflare R2 (10 GB free tier, `$0` egress) empties post-sync (`cleanup_remote=True`).
- Colab Hub stays optional (`enqueue_if_offline=False`); local laptop XTTS is removed.

@answer scope="RunPod Spot · R2 transit · Colab Hub · OpenRouter · Unified voice"
@meta locale=en feedback_links=false repo_url="git@github-personal:Sarthak2233/clawupload.git" repo_revision="a9f460ec9e84c4d3c485b84dad8012c1f3de9a83" repo_link_mode=local-only

@source rp_boot title="RunPod bootstrap EXIT trap" path=docker/runpod_worker/bootstrap.sh lines=1:18
@source r2_guard title="R2 mailbox secret guard" path=app/services/runpod/r2_mailbox.py lines=28:46
@source price_src title="OpenRouter pricing fetcher" path=app/utils/openrouter_pricing.py lines=1:18

## Distributed compute topology (CPU host + cloud lanes) {#topo-panel}

@diagram architecture id=topo-arch source=candidates/distributed_gpu_topology.architecture.json title="Distributed Compute Topology"

| Backend | Default tasks | Wallet safety |
| --- | --- | --- |
| OpenRouter API | `llm`, `critic`, optional API failover | Keys stay on CPU host only {good:Safe} |
| RunPod Spot GPU | `image`, `video`, `voice`, `lipsync`, `transcribe`, `repair` | `volumeInGb=0`, `DELETE /v2/pods/{id}`, `$5.00` cap {good:Capped} |
| Colab Hub (Opt) | Free `T4`/`TPU v5e-1` or Pro `L4`/`A100` | Zero-tunnel Drive mailbox, `enqueue_if_offline=False` |
| Local FFmpeg | Final stitch and `$0` CPU patches | Runs locally on CPU {good:Free} |

@code id=r2-code source=r2_guard language=python

## RunPod ephemeral batch lifecycle {#rp-life-panel}

@diagram lifecycle id=rp-lc source=candidates/runpod_batch_lifecycle.lifecycle.json title="RunPod Ephemeral Batch Pod Lifecycle (REST v2)"

@code id=boot-code source=rp_boot language=bash

## Look Bible, DoP & model routing dataflow {#story-df-panel}

@diagram dataflow id=story-df source=candidates/ai_storytelling_matrix.dataflow.json title="Cinema Look Bible, DoP & Model Routing Dataflow"

## Unified voice engine & live pricing dataflow {#voice-df-panel}

@diagram dataflow id=voice-df source=candidates/unified_voice_and_pricing_routing.dataflow.json title="Unified Voice Engine, Routing Presets & Live Pricing Flow"

@code id=price-code source=price_src language=python

## Wallet-safety checklist {#wallet-checks}

- [ ] Verify `auto_launch_pod` is `False` and `storage_mode` is `"ephemeral"`.
- [ ] Verify `max_session_usd` defaults to `5.0` and Dead-Man Switch is active.
- [ ] Verify `cleanup_remote=True` and `skip_if_done=True` on R2 transit.
- [ ] Confirm `TPU v5e-1` receives `llm_batch`/`hello_gpu`/`python_script` only.
