# LangGraph Workflows & Live Execution Tracking Guide

This guide explains how every deterministic and agentic workflow runs, where checkpoints and traces live, and how to **see which agent/node is running and where every track reached** using [`docs/workflow_tracker.html`](workflow_tracker.html).

![LangGraph Dual-Thread Map](../assets/svg_files/langgraph_workflow_tracker.svg)

---

## 1. The 4 Execution Tracks at a Glance

| Track | Engine | Checkpoints | Human Gates |
|---|---|---|---|
| **Shorts (`shorts_pipeline.py`)** | Deterministic straight line | `temp/run_state.json` (scoped per channel) | None (aborts upload if `> 180s`) |
| **Long (`long_video_pipeline.py`)** | Deterministic + upstream `topic_curator.py` (`P10`) | `temp/run_state.json` | None |
| **`CinemaCrewGraph` (`crew_graph.py`)** | **LangGraph `StateGraph` + `SqliteSaver`** | `output/cinema_graph.db` (`thread_id = run_id`) | `cast_reconcile` pause + **`Story` `interrupt()`** |
| **`CinemaReviewLoop` (`review_loop.py`)** | **LangGraph `StateGraph` + `SqliteSaver`** | `output/cinema_graph.db` (`thread_id = f"{run_id}:review"`) | **`Repair` `interrupt()`** (when `auto_reedit_gpu=False`) |

> Shorts and Long **never** enter LangGraph loops. Both LangGraph graphs run on **CPU + cheap OpenRouter APIs while the GPU is OFF (`\$0/hr`)**.

---

## 2. Exact Node & Edge Contracts

### A. `CinemaCrewGraph` (`thread_id = run_id`)
1. `screenwriter` → calls `writer_fn` or `build_beat_sheet()` (`phase="story_planned"`)
2. `cast_reconcile` → calls `reconcile_script_cast()` enforcing `auto_cast_policy` (`confirm_all | auto_minor_only | auto_all`)
   - **Conditional exit (`route_after_cast`):** if `casting_report.paused_for_casting` → `END` (`phase="awaiting_casting"`)
3. `director_dp` → builds `shot_list` (`build_shot_list()`)
4. `script_supervisor` → calls `audit_continuity()` (outfits, reuse IDs, lifecycle, pinned cast, plot mandates, cinematography warnings)
5. `cost_gate` → calls `provider_cost_gate.evaluate_movie_cost_gate()` (RunPod `batch_plan` vs OpenRouter `estimate_movie_cost` vs Colab failover)
   - **Conditional exit (`route_after_cost`):** if `phase == "blocked_budget_cap"` → `END`
6. `human_story_approval` → **`interrupt({"gate": "Story", ...})`** → resumes via `Command(resume={"approved": bool, "note": str})` without re-running `screenwriter`

### B. `CinemaReviewLoop` (`thread_id = "{run_id}:review"`)
1. `critic` → increments `pass_index`, samples frames via FFmpeg (up to 24 shots), calls OpenRouter multimodal or deterministic fallback, writes **`edit_notes_v{pass_index}.json`**
   - **Conditional (`route_after_critic`):** `mark_passed` (if `pass` / no edits), `mark_max_passes` (if `pass_index > max_review_passes`), or `apply_cpu_patches`
2. `apply_cpu_patches` → runs `ffmpeg_patcher.apply_cpu_edit_notes()` producing `scene_XXX_patched.mp4` (`\$0` CPU; keeps originals)
3. `gpu_cost_gate` → evaluates exact `repair_jobs` against active provider cap
   - **Conditional (`route_after_gate`):** `END` (no GPU notes or `blocked_repair_budget_cap`), `rerender_dirty_shots` (if `auto_reedit_gpu=True`), or `human_repair_approval`
4. `human_repair_approval` → **`interrupt({"gate": "Repair", ...})`** → resumes via `POST /v1/movie/runs/{u}/{id}/approve-repair` or `./run.sh movie approve-repair`
5. `rerender_dirty_shots` → invokes `rerender_fn(dirty_shots, gpu_notes)`, writes `repair_manifest.json`
   - **Conditional (`route_after_rerender`):** `mark_max_passes` if `pass_index >= max_review_passes` (default `2`), else loops back to `critic`

---

## 3. How Execution Tracking Works (`events.jsonl` + Visualizer)

Every pipeline run writes secret-free JSONL lines flushed immediately under a thread lock to:
```text
output/traces/<pipeline>/<run_id>/events.jsonl
```

### The 7 Event Types
| Event | What it tracks |
|---|---|
| `run_start` | `channel`, `universe_id`, redacted config snapshot |
| `route_decision` | `task_type`, `scene_index`, `chosen_backend`, `reason` |
| `model_io` | `provider`, `model`, `prompt_sha256`, preview, latency, tokens, `estimated_usd`, status (+ optional OTel span when `CLAWUPLOAD_OTEL_ENDPOINT` is set) |
| `frame_chain` | `shot_index`, `location_id`, `anchor_source` (`keyframe` / `prev_last_frame`) |
| `lipsync` | `shot_index`, `lipsync_provider`, `status`, `voice_timbre_warning` |
| `spend_gate` | `shot_index`, `kind`, `estimated_usd`, `spent_so_far_usd`, `cap_usd`, `decision` |
| `run_end` | `status` (`completed` / `failed`), `duration_ms`, `summary` |

### Three Ways to Inspect Which Agent / Node Is Running
1. **Interactive Visualizer — [`docs/workflow_tracker.html`](workflow_tracker.html):**
   - **Interactive Demo / Step Mode:** Walk through `Shorts`, `Long`, `CinemaCrewGraph`, or `CinemaReviewLoop` node by node, including pausing at `Gate A` / `Repair` and choosing **Approve / Reject / Over-Cap**.
   - **Drop or Paste Real `events.jsonl`:** Drag any `output/traces/<pipeline>/<run_id>/events.jsonl` file onto the page (100% offline, zero server required) to replay every route, model call, cost check, and failure live on the graph.
   - **Optional Live Polling:** Enter your local Control API URL + Bearer token + `run_id` to poll `GET /v1/runs/{run_id}/trace` every 2s while a run is active.
2. **CLI:**
   ```bash
   PYTHONPATH=app venv/bin/python -m cli.main runs list
   PYTHONPATH=app venv/bin/python -m cli.main runs trace --run-id <run_id>
   ```
3. **PWA (`client/`):** Click **Trace** on any run in **Dashboard**, **Create**, or **Cinema Studio → Runs & Gates** (`TraceDrawer.tsx`).

### Recommended Future Instrumentation (Optional Backend Follow-Up)
Currently `CinemaCrewGraph` and `CinemaReviewLoop` emit `model_io` / `route_decision` inside LLM and critic calls, and `_summarize_events()` counts `cache`, `colab_hub`, `openrouter`, `gtts`, and `musetalk`. Adding:
- explicit `graph_node` (`enter` / `exit` / `interrupt`) events in `run_trace.py`, and
- a `runpod_calls` counter in `_summarize_events()`

will turn `workflow_tracker.html` into a true sub-second live agent debugger for RunPod + LangGraph runs.
