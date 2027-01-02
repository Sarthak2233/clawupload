"""Read-only LangGraph checkpoint and unified workflow state inspector.

Guarantees:
- Never creates or migrates ``output/cinema_graph.db`` on GET requests.
- Opens SQLite strictly via ``mode=ro`` URI with a short lock timeout.
- Degrades gracefully to ``events.jsonl`` and on-disk movie artifacts on lock/corruption.
- Resolves ``channel`` deterministically without cross-channel leakage.
- Redacts secrets/base64 and bounds checkpoint history/previews for phone polling.
"""

from __future__ import annotations

import json
import os
import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from services.control_plane.run_registry import list_runs as list_registry_runs
from services.observability.run_trace import (
    _summarize_events,
    list_run_traces,
    load_run_trace,
    redact_value,
)

SAFE_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
DEFAULT_GRAPH_DB = Path("output") / "cinema_graph.db"
DEFAULT_MOVIES_ROOT = Path("output") / "movies"
DEFAULT_STALL_SECONDS = 600.0

CREW_NODES: list[dict[str, str]] = [
    {
        "id": "screenwriter",
        "title": "screenwriter",
        "sub": "Drafts episode beat sheet",
        "module": "crew_graph.py → build_beat_sheet()",
        "artifact": "beat_sheet.json",
        "rule": "Unconditional → cast_reconcile",
    },
    {
        "id": "cast_reconcile",
        "title": "cast_reconcile",
        "sub": "Enforces auto_cast_policy & authority",
        "module": "casting_director.py → reconcile_script_cast()",
        "artifact": "casting_report.json, casting_ledger.yaml",
        "rule": "If paused_for_casting → END (awaiting_casting)",
        "branch": "exit: awaiting_casting",
    },
    {
        "id": "director_dp",
        "title": "director_dp",
        "sub": "Plans shots, lenses & framing",
        "module": "shot_planner.py → build_shot_list()",
        "artifact": "shot_list.json",
        "rule": "Unconditional → script_supervisor",
    },
    {
        "id": "script_supervisor",
        "title": "script_supervisor",
        "sub": "Audits continuity, props & mandates",
        "module": "continuity_supervisor.py → audit_continuity()",
        "artifact": "continuity_report.json",
        "rule": "Unconditional → cost_gate",
    },
    {
        "id": "cost_gate",
        "title": "cost_gate",
        "sub": "Provider-aware budget cap check",
        "module": "provider_cost_gate.py → evaluate_movie_cost_gate()",
        "artifact": "cost_estimate.json",
        "rule": "If blocked_budget_cap → END",
        "branch": "exit: blocked_budget_cap",
    },
    {
        "id": "human_story_approval",
        "title": "human_story_approval",
        "sub": "Gate A human interrupt before GPU",
        "module": "crew_graph.py → interrupt({'gate': 'Story'})",
        "artifact": "approvals.Story in SqliteSaver",
        "rule": "Waits for explicit Approve or Reject",
        "branch": "interrupt: Story",
    },
]

REVIEW_NODES: list[dict[str, str]] = [
    {
        "id": "critic",
        "title": "critic",
        "sub": "Samples frames & writes edit_notes",
        "module": "director_critic.py → critique_movie_render()",
        "artifact": "edit_notes_v{pass}.json",
        "rule": "pass → mark_passed; >max → mark_max_passes; else → apply_cpu_patches",
        "branch": "exit: pass / max",
    },
    {
        "id": "apply_cpu_patches",
        "title": "apply_cpu_patches",
        "sub": "$0 CPU FFmpeg trim/grade/audio edits",
        "module": "ffmpeg_patcher.py → apply_cpu_edit_notes()",
        "artifact": "scene_XXX_patched.mp4 (originals kept)",
        "rule": "Unconditional → gpu_cost_gate",
    },
    {
        "id": "gpu_cost_gate",
        "title": "gpu_cost_gate",
        "sub": "Prices dirty_shots repair vs cap",
        "module": "provider_cost_gate.py → evaluate_movie_cost_gate()",
        "artifact": "repair_cost_gate",
        "rule": "No GPU notes → END; over cap → blocked",
        "branch": "exit: blocked / cpu_only",
    },
    {
        "id": "human_repair_approval",
        "title": "human_repair_approval",
        "sub": "Repair gate interrupt before re-render",
        "module": "review_loop.py → interrupt({'gate': 'Repair'})",
        "artifact": "repair_approvals in SqliteSaver",
        "rule": "Skipped if auto_reedit_gpu=True",
        "branch": "interrupt: Repair",
    },
    {
        "id": "rerender_dirty_shots",
        "title": "rerender_dirty_shots",
        "sub": "Re-renders only dirty_shots",
        "module": "review_loop.py → rerender_fn(dirty_shots)",
        "artifact": "repair_manifest.json",
        "rule": "Loops to critic while pass_index < max_review_passes",
        "branch": "loop → critic",
    },
    {
        "id": "mark_passed",
        "title": "mark_passed",
        "sub": "Final cut passed Director Critic",
        "module": "review_loop.py → END",
        "artifact": "phase=review_passed",
        "rule": "Terminal node",
    },
    {
        "id": "mark_max_passes",
        "title": "mark_max_passes",
        "sub": "Stopped at max_review_passes cap",
        "module": "review_loop.py → END",
        "artifact": "phase=review_max_passes_reached",
        "rule": "Terminal node",
    },
]

SHORTS_NODES: list[dict[str, str]] = [
    {"id": "topic_store", "title": "Topic Queue", "sub": "Claims next Shorts idea", "module": "topic_store.py", "artifact": "topics/shorts_<CH>.txt", "rule": "Deterministic"},
    {"id": "script_writer", "title": "Script Writer", "sub": "Hook-driven vertical script", "module": "script_writer.py", "artifact": "script JSON", "rule": "Deterministic"},
    {"id": "scene_builder", "title": "Scene Builder", "sub": "Splits script into timed beats", "module": "scene_builder.py", "artifact": "scene plan", "rule": "Deterministic"},
    {"id": "image_generator", "title": "Visuals (9:16)", "sub": "Stills / silent clips", "module": "image_generator.py", "artifact": "temp/images/*", "rule": "PublishReuseService"},
    {"id": "voice_generator", "title": "Voiceover", "sub": "Single-engine TTS router", "module": "voice_generator.py", "artifact": "temp/audio/*.wav", "rule": "voice_cache"},
    {"id": "composer", "title": "Composer", "sub": "9:16 FFmpeg + burned subs", "module": "composer.py", "artifact": "final MP4", "rule": "zoom_ratio=0.02"},
    {"id": "duration_guard", "title": "Duration Guard", "sub": "Aborts upload if >180s", "module": "shorts_pipeline.py", "artifact": "duration check", "rule": "guard: <=180s", "branch": "guard: <=180s"},
    {"id": "youtube_uploader", "title": "YouTube Upload", "sub": "Per-channel OAuth + playlist", "module": "youtube_uploader.py", "artifact": "video ID", "rule": "Terminal"},
]

LONG_NODES: list[dict[str, str]] = [
    {"id": "topic_curator", "title": "Topic Curator", "sub": "Optional P10 upstream queue", "module": "topic_curator.py", "artifact": "topics/long_<NICHE>.txt", "rule": "Upstream only"},
    {"id": "script_writer", "title": "Script Writer", "sub": "Educational narrative script", "module": "script_writer.py", "artifact": "script JSON", "rule": "Deterministic"},
    {"id": "scene_builder", "title": "Scene Builder", "sub": "Structured visual beats", "module": "scene_builder.py", "artifact": "scene plan", "rule": "Deterministic"},
    {"id": "visual_assets", "title": "Visuals (16:9)", "sub": "Hybrid silent clips + stills", "module": "image_generator.py", "artifact": "16:9 clips", "rule": "PublishReuseService"},
    {"id": "voice_generator", "title": "Voiceover", "sub": "Emotion/pace shaped TTS", "module": "voice_generator.py", "artifact": "narration WAV", "rule": "voice_cache"},
    {"id": "composer", "title": "Composer", "sub": "16:9 FFmpeg, no burned subs", "module": "composer.py", "artifact": "final 16:9 MP4", "rule": "zoom_ratio=0.02"},
    {"id": "youtube_uploader", "title": "YouTube Upload", "sub": "Niche-matched playlist", "module": "youtube_uploader.py", "artifact": "video ID", "rule": "Terminal"},
]


def is_safe_id(raw: str | None) -> bool:
    return bool(raw and SAFE_ID_RE.match(raw) and ".." not in raw)


def get_graph_db_path() -> Path:
    override = os.getenv("CLAWUPLOAD_CINEMA_GRAPH_DB", "").strip()
    return Path(override) if override else DEFAULT_GRAPH_DB


def _safe_json_loads(path: Path) -> dict[str, Any] | None:
    try:
        if not path.is_file():
            return None
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except (OSError, json.JSONDecodeError, ValueError):
        return None


def _parse_iso(ts: str | None) -> datetime | None:
    if not ts:
        return None
    try:
        parsed = datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def _is_stalled(
    status: str,
    updated_at: str | None,
    *,
    channel: str | None,
    active_channels: set[str] | None,
    stall_seconds: float = DEFAULT_STALL_SECONDS,
) -> bool:
    if status != "running":
        return False
    norm_ch = channel.strip().upper() if channel else None
    if active_channels is not None and norm_ch and norm_ch in active_channels:
        return False
    dt = _parse_iso(updated_at)
    if dt is None:
        return False
    age = (datetime.now(timezone.utc) - dt).total_seconds()
    return age >= stall_seconds


def _find_movie_dir(run_id: str, universe_id: str | None, movies_root: Path) -> tuple[str | None, Path | None]:
    if not movies_root.is_dir() or not is_safe_id(run_id):
        return None, None
    if universe_id and is_safe_id(universe_id):
        cand = movies_root / universe_id / run_id
        if cand.is_dir():
            return universe_id, cand
        return universe_id, None
    try:
        for uni in sorted(movies_root.iterdir()):
            if not uni.is_dir():
                continue
            cand = uni / run_id
            if cand.is_dir():
                return uni.name, cand
    except OSError:
        return None, None
    return None, None


def _read_thread_checkpoint_ro(db_path: Path, thread_id: str) -> tuple[str, dict[str, Any] | None]:
    """Read latest checkpoint + bounded history using SQLite read-only URI mode.

    Returns (source_status, payload) where source_status is:
    - "missing": DB file does not exist (never creates it)
    - "sqlite_ro": read cleanly via mode=ro
    - "locked_fallback": DB exists but was locked/corrupt/unreadable
    - "no_thread": DB exists and opened cleanly, no checkpoint for thread_id
    """
    if not db_path.is_file():
        return "missing", None

    uri = f"file:{db_path.resolve()}?mode=ro"
    conn: sqlite3.Connection | None = None
    try:
        conn = sqlite3.connect(uri, uri=True, timeout=0.5)
        cur = conn.cursor()
        # Verify the checkpoints table exists before querying
        cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='checkpoints'")
        if cur.fetchone() is None:
            return "no_thread", None
        cur.execute(
            "SELECT checkpoint_id, type, checkpoint, metadata FROM checkpoints "
            "WHERE thread_id = ? ORDER BY checkpoint_id DESC LIMIT 20",
            (thread_id,),
        )
        rows = cur.fetchall()
        if not rows:
            return "no_thread", None
    except (sqlite3.Error, OSError):
        return "locked_fallback", None
    finally:
        if conn is not None:
            try:
                conn.close()
            except sqlite3.Error:
                pass

    # Decode latest state values + pending writes using LangGraph's serde when available
    history: list[dict[str, Any]] = []
    values: dict[str, Any] = {}
    interrupt_payload: dict[str, Any] | None = None
    next_nodes: list[str] = []
    try:
        from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer

        serde = JsonPlusSerializer()
        for idx, (cid, ctype, blob, meta_blob) in enumerate(rows):
            meta_obj: dict[str, Any] = {}
            try:
                if meta_blob:
                    meta_bytes = meta_blob.encode("utf-8") if isinstance(meta_blob, str) else meta_blob
                    decoded_meta = serde.loads_typed(("json", meta_bytes)) if isinstance(meta_bytes, bytes) else {}
                    if isinstance(decoded_meta, dict):
                        meta_obj = decoded_meta
            except Exception:
                meta_obj = {}
            raw_writes = meta_obj.get("writes")
            writes_dict = raw_writes if isinstance(raw_writes, dict) else {}
            write_nodes = [str(k) for k in writes_dict.keys() if not str(k).startswith("__")]
            history.append(
                {
                    "checkpoint_id": str(cid),
                    "step": meta_obj.get("step"),
                    "source": meta_obj.get("source"),
                    "nodes": write_nodes[:6],
                }
            )
            if idx == 0:
                cp_obj = serde.loads_typed((ctype, blob))
                if isinstance(cp_obj, dict):
                    raw_vals = cp_obj.get("channel_values") or {}
                    if isinstance(raw_vals, dict):
                        values = raw_vals
                        for k, v in raw_vals.items():
                            if str(k).startswith("branch:to:"):
                                next_nodes.append(str(k).split("branch:to:", 1)[1])
        # Inspect writes table for __interrupt__ entries on the latest checkpoint
        latest_cid = rows[0][0]
        conn2 = sqlite3.connect(uri, uri=True, timeout=0.5)
        try:
            cur2 = conn2.cursor()
            cur2.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='writes'")
            if cur2.fetchone() is not None:
                cur2.execute(
                    "SELECT task_id, channel, type, value FROM writes "
                    "WHERE thread_id = ? AND checkpoint_id = ? AND channel = '__interrupt__'",
                    (thread_id, latest_cid),
                )
                wrows = cur2.fetchall()
                for _tid, _ch, wtype, wval in wrows:
                    decoded = serde.loads_typed((wtype, wval))
                    interrupt_payload = _extract_interrupt_dict(decoded)
                    if interrupt_payload is not None:
                        break
        finally:
            conn2.close()
    except Exception:
        # Fallback cleanly: we still know checkpoints exist from SQLite row count.
        if not history:
            history = [{"checkpoint_id": str(r[0]), "nodes": []} for r in rows]

    return "sqlite_ro", {
        "values": _summarize_state_values(values),
        "raw_phase": str(values.get("phase") or ""),
        "raw_universe_id": values.get("universe_id"),
        "next_nodes": sorted(set(next_nodes)),
        "interrupt_payload": redact_value(interrupt_payload) if interrupt_payload else None,
        "checkpoints": history[:20],
        "raw_values_ref": {
            "approvals": values.get("approvals") if isinstance(values.get("approvals"), dict) else {},
            "casting_report": values.get("casting_report") if isinstance(values.get("casting_report"), dict) else {},
            "continuity_report": values.get("continuity_report") if isinstance(values.get("continuity_report"), dict) else {},
            "cost_gate_decision": values.get("cost_gate_decision") if isinstance(values.get("cost_gate_decision"), dict) else {},
            "repair_cost_gate": values.get("repair_cost_gate") if isinstance(values.get("repair_cost_gate"), dict) else {},
            "dirty_shots": values.get("dirty_shots") if isinstance(values.get("dirty_shots"), list) else [],
            "patched_cpu_shots": values.get("patched_cpu_shots") if isinstance(values.get("patched_cpu_shots"), list) else [],
            "pass_index": values.get("pass_index"),
            "verdict": values.get("verdict"),
            "updated_at": values.get("updated_at"),
        },
    }


def _extract_interrupt_dict(decoded: Any) -> dict[str, Any] | None:
    if isinstance(decoded, (list, tuple)) and decoded:
        decoded = decoded[0]
    if hasattr(decoded, "value"):
        decoded = decoded.value
    if isinstance(decoded, dict):
        return decoded
    return {"raw": str(decoded)[:400]} if decoded is not None else None


def _summarize_state_values(values: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key in ("phase", "universe_id", "render_mode", "duration_sec", "pass_index", "max_review_passes", "verdict", "updated_at"):
        if key in values and values[key] is not None:
            out[key] = values[key]
    beat = values.get("beat_sheet")
    if isinstance(beat, dict):
        out["scene_count"] = len(beat.get("scenes") or [])
    shots = values.get("shot_list")
    if isinstance(shots, dict):
        out["shot_count"] = len(shots.get("shots") or shots.get("scenes") or [])
    elif isinstance(shots, list):
        out["shot_count"] = len(shots)
    if isinstance(values.get("dirty_shots"), list):
        out["dirty_shots_count"] = len(values["dirty_shots"])
    if isinstance(values.get("patched_cpu_shots"), list):
        out["patched_cpu_shots_count"] = len(values["patched_cpu_shots"])
    if isinstance(values.get("characters"), list):
        out["characters"] = [str(c) for c in values["characters"][:12]]
    if isinstance(values.get("active_plot_mandates"), list):
        out["mandates_count"] = len(values["active_plot_mandates"])
    return redact_value(out)


def _events_for_node(events: list[dict[str, Any]], node_id: str) -> list[dict[str, Any]]:
    matched: list[dict[str, Any]] = []
    for ev in events:
        if ev.get("event_type") == "graph_node" and str(ev.get("node") or "") == node_id:
            matched.append(redact_value(ev))
        elif ev.get("event_type") == "spend_gate" and node_id in ("cost_gate", "gpu_cost_gate"):
            matched.append(redact_value(ev))
        elif ev.get("event_type") == "route_decision":
            task = str(ev.get("task_type") or "").lower()
            if node_id in ("image_generator", "visual_assets") and ("image" in task or "clip" in task or "comfy" in task):
                matched.append(redact_value(ev))
            elif node_id == "voice_generator" and ("tts" in task or "voice" in task):
                matched.append(redact_value(ev))
            elif node_id == "script_writer" and "llm" in task:
                matched.append(redact_value(ev))
    return matched[-12:]


def _derive_crew_nodes(
    phase: str,
    interrupt_payload: dict[str, Any] | None,
    events: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], str | None, str | None]:
    phase_l = (phase or "").lower()
    seen_exit = {str(e.get("node")) for e in events if e.get("event_type") == "graph_node" and e.get("status") == "exit"}
    seen_enter = {str(e.get("node")) for e in events if e.get("event_type") == "graph_node" and e.get("status") == "enter"}
    seen_err = {str(e.get("node")) for e in events if e.get("event_type") == "graph_node" and e.get("status") == "error"}

    statuses: dict[str, str] = {n["id"]: "idle" for n in CREW_NODES}
    order = [n["id"] for n in CREW_NODES]
    waiting_gate: str | None = None
    active_node: str | None = None

    if interrupt_payload and str(interrupt_payload.get("gate") or "").lower() == "story":
        waiting_gate = "Story"
    elif phase_l == "awaiting_story_approval":
        waiting_gate = "Story"
    elif phase_l == "awaiting_casting":
        waiting_gate = "Casting"

    completed_upto = -1
    if phase_l in ("ready_for_render", "rendered", "story_rejected", "blocked_at_approval"):
        completed_upto = len(order) - 1
    elif phase_l == "awaiting_story_approval" or waiting_gate == "Story":
        completed_upto = 4
    elif phase_l == "blocked_budget_cap":
        completed_upto = 3
        statuses["cost_gate"] = "blocked"
        statuses["human_story_approval"] = "skipped"
        active_node = "cost_gate"
    elif phase_l == "awaiting_casting":
        completed_upto = 0
        statuses["cast_reconcile"] = "waiting_gate"
        for sk in order[2:]:
            statuses[sk] = "skipped"
        active_node = "cast_reconcile"
    elif phase_l == "cast_reconciled":
        completed_upto = 1
    elif phase_l == "story_planned":
        completed_upto = 0

    for idx, nid in enumerate(order):
        if idx <= completed_upto and statuses[nid] == "idle":
            statuses[nid] = "completed"
        if nid in seen_exit and statuses[nid] == "idle":
            statuses[nid] = "completed"
        elif nid in seen_enter and nid not in seen_exit and statuses[nid] == "idle":
            statuses[nid] = "running"
            active_node = nid
        if nid in seen_err:
            statuses[nid] = "failed"
            active_node = nid

    if waiting_gate == "Story":
        statuses["human_story_approval"] = "waiting_gate"
        active_node = "human_story_approval"
    elif phase_l == "story_rejected":
        statuses["human_story_approval"] = "failed"
        active_node = "human_story_approval"

    nodes = [
        {
            **spec,
            "status": statuses[spec["id"]],
            "events": _events_for_node(events, spec["id"]),
        }
        for spec in CREW_NODES
    ]
    return nodes, active_node, waiting_gate


def _derive_review_nodes(
    phase: str,
    interrupt_payload: dict[str, Any] | None,
    events: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], str | None, str | None]:
    phase_l = (phase or "").lower()
    statuses: dict[str, str] = {n["id"]: "idle" for n in REVIEW_NODES}
    waiting_gate: str | None = None
    active_node: str | None = None

    if interrupt_payload and str(interrupt_payload.get("gate") or "").lower() == "repair":
        waiting_gate = "Repair"
    elif phase_l == "awaiting_repair_approval":
        waiting_gate = "Repair"

    if phase_l == "review_passed":
        statuses["critic"] = "completed"
        statuses["mark_passed"] = "completed"
        for nid in ("apply_cpu_patches", "gpu_cost_gate", "human_repair_approval", "rerender_dirty_shots", "mark_max_passes"):
            statuses[nid] = "skipped"
        active_node = "mark_passed"
    elif phase_l == "review_max_passes_reached":
        statuses["critic"] = "completed"
        statuses["mark_max_passes"] = "completed"
        active_node = "mark_max_passes"
    elif phase_l == "cpu_only_complete":
        statuses["critic"] = "completed"
        statuses["apply_cpu_patches"] = "completed"
        statuses["gpu_cost_gate"] = "completed"
        for nid in ("human_repair_approval", "rerender_dirty_shots"):
            statuses[nid] = "skipped"
        active_node = "gpu_cost_gate"
    elif phase_l == "blocked_repair_budget_cap":
        statuses["critic"] = "completed"
        statuses["apply_cpu_patches"] = "completed"
        statuses["gpu_cost_gate"] = "blocked"
        for nid in ("human_repair_approval", "rerender_dirty_shots"):
            statuses[nid] = "skipped"
        active_node = "gpu_cost_gate"
    elif waiting_gate == "Repair":
        statuses["critic"] = "completed"
        statuses["apply_cpu_patches"] = "completed"
        statuses["gpu_cost_gate"] = "completed"
        statuses["human_repair_approval"] = "waiting_gate"
        active_node = "human_repair_approval"
    elif phase_l == "repair_rejected":
        statuses["critic"] = "completed"
        statuses["apply_cpu_patches"] = "completed"
        statuses["gpu_cost_gate"] = "completed"
        statuses["human_repair_approval"] = "failed"
        statuses["rerender_dirty_shots"] = "skipped"
        active_node = "human_repair_approval"
    elif phase_l == "rerendered":
        statuses["critic"] = "completed"
        statuses["apply_cpu_patches"] = "completed"
        statuses["gpu_cost_gate"] = "completed"
        statuses["human_repair_approval"] = "completed"
        statuses["rerender_dirty_shots"] = "completed"
        active_node = "rerender_dirty_shots"

    for ev in events:
        if ev.get("event_type") == "graph_node" and ev.get("graph") == "CinemaReviewLoop":
            nid = str(ev.get("node") or "")
            if nid in statuses:
                if ev.get("status") == "error":
                    statuses[nid] = "failed"
                    active_node = nid
                elif ev.get("status") == "enter" and statuses[nid] == "idle":
                    statuses[nid] = "running"
                    active_node = nid
                elif ev.get("status") == "exit" and statuses[nid] == "idle":
                    statuses[nid] = "completed"

    nodes = [
        {
            **spec,
            "status": statuses[spec["id"]],
            "events": _events_for_node(events, spec["id"]),
        }
        for spec in REVIEW_NODES
    ]
    return nodes, active_node, waiting_gate


def _derive_linear_nodes(
    pipeline: str,
    status: str,
    events: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], str | None]:
    specs = LONG_NODES if pipeline == "long" else SHORTS_NODES
    seen_nodes = {str(e.get("node")) for e in events if e.get("event_type") == "graph_node"}
    active_node: str | None = None
    nodes: list[dict[str, Any]] = []
    for spec in specs:
        matched = _events_for_node(events, spec["id"])
        st = "idle"
        if status == "completed":
            st = "completed"
        elif status == "failed" and (spec["id"] in seen_nodes or matched):
            st = "failed"
            active_node = spec["id"]
        elif status in ("running", "stalled") and matched:
            st = "running" if status == "running" else "blocked"
            active_node = spec["id"]
        elif spec["id"] in seen_nodes:
            st = "completed"
        nodes.append({**spec, "status": st, "events": matched})
    if status == "completed" and specs:
        active_node = specs[-1]["id"]
    elif status == "running" and active_node is None and specs:
        active_node = specs[0]["id"]
        nodes[0]["status"] = "running"
    return nodes, active_node


def _resolve_channel(
    trace_channel: str | None,
    manifest: dict[str, Any] | None,
    registry_channel: str | None,
) -> str | None:
    for cand in (trace_channel, (manifest or {}).get("channel"), registry_channel):
        if cand and str(cand).strip():
            return str(cand).strip().upper()
    return None


def inspect_workflow_graph(
    run_id: str,
    *,
    universe_id: str | None = None,
    movies_root: Path | None = None,
    active_channels: set[str] | None = None,
) -> dict[str, Any] | None:
    """Inspect a run's live graph state, checkpoints, and trace events without mutating disk."""
    if not is_safe_id(run_id):
        raise ValueError("Invalid run_id")
    if universe_id is not None and universe_id != "" and not is_safe_id(universe_id):
        raise ValueError("Invalid universe_id")

    mroot = movies_root if movies_root is not None else DEFAULT_MOVIES_ROOT
    db_path = get_graph_db_path()
    trace = load_run_trace(run_id)
    events = list((trace or {}).get("events") or [])
    summary = (trace or {}).get("summary") or _summarize_events(events)

    reg_rec = next((r for r in list_registry_runs() if r.run_id == run_id), None)
    found_uni, run_dir = _find_movie_dir(run_id, universe_id or (trace or {}).get("universe_id"), mroot)
    manifest = _safe_json_loads(run_dir / "manifest.json") if run_dir else None
    approvals_file = _safe_json_loads(run_dir / "approvals.json") if run_dir else None

    crew_src, crew_data = _read_thread_checkpoint_ro(db_path, run_id)
    rev_src, rev_data = _read_thread_checkpoint_ro(db_path, f"{run_id}:review")

    if trace is None and reg_rec is None and run_dir is None and crew_src in ("missing", "no_thread") and rev_src in ("missing", "no_thread"):
        return None

    pipeline = str(
        (trace or {}).get("pipeline")
        or (reg_rec.pipeline if reg_rec else None)
        or ("movie" if (run_dir or crew_data or rev_data) else "shorts")
    ).lower()

    resolved_uni = found_uni or (crew_data or {}).get("raw_universe_id") or (trace or {}).get("universe_id")
    channel = _resolve_channel(
        (trace or {}).get("channel"),
        manifest,
        reg_rec.channel if reg_rec else None,
    )

    # Determine checkpoint_source honestly
    if crew_src == "sqlite_ro" or rev_src == "sqlite_ro":
        checkpoint_source = "sqlite_ro"
    elif crew_src == "locked_fallback" or rev_src == "locked_fallback":
        checkpoint_source = "locked_fallback"
    elif trace is not None:
        checkpoint_source = "trace_fallback"
    elif run_dir is not None:
        checkpoint_source = "disk_fallback"
    else:
        checkpoint_source = "missing"

    updated_at = (
        (crew_data or {}).get("raw_values_ref", {}).get("updated_at")
        or (rev_data or {}).get("raw_values_ref", {}).get("updated_at")
        or (events[-1].get("ts") if events else None)
        or (reg_rec.created_at if reg_rec else None)
    )

    waiting_gate: str | None = None
    gate_source: str | None = None
    review_thread: dict[str, Any] | None = None
    checkpoints: list[dict[str, Any]] = []
    interrupt_payload: dict[str, Any] | None = None
    next_nodes: list[str] = []
    state_summary: dict[str, Any] = {}
    phase = ""

    if pipeline == "movie":
        phase = str(
            (crew_data or {}).get("raw_phase")
            or (manifest or {}).get("phase")
            or (reg_rec.stage if reg_rec else "")
            or "intake"
        )
        interrupt_payload = (crew_data or {}).get("interrupt_payload")
        next_nodes = list((crew_data or {}).get("next_nodes") or [])
        checkpoints = list((crew_data or {}).get("checkpoints") or [])
        state_summary = dict((crew_data or {}).get("values") or {})
        nodes, active_node, crew_gate = _derive_crew_nodes(phase, interrupt_payload, events)
        if crew_gate:
            waiting_gate = crew_gate
            gate_source = "langgraph_interrupt" if crew_src == "sqlite_ro" else "file_approvals"
        elif approvals_file:
            for stage in ("Story", "CanonRefs", "Board", "Picture"):
                st = (approvals_file.get(stage) or {}).get("status")
                if st in ("pending", "waiting"):
                    waiting_gate = stage
                    gate_source = "file_approvals"
                    break

        if rev_data is not None:
            rev_phase = str(rev_data.get("raw_phase") or "")
            rev_int = rev_data.get("interrupt_payload")
            rev_nodes, rev_active, rev_gate = _derive_review_nodes(rev_phase, rev_int, events)
            review_thread = {
                "thread_id": f"{run_id}:review",
                "phase": rev_phase,
                "active_node": rev_active,
                "waiting_gate": rev_gate,
                "gate_source": "repair_interrupt" if rev_gate else None,
                "interrupt_payload": rev_int,
                "values": rev_data.get("values") or {},
                "checkpoints": rev_data.get("checkpoints") or [],
                "nodes": rev_nodes,
            }
            if rev_gate and not waiting_gate:
                waiting_gate = rev_gate
                gate_source = "repair_interrupt"

        if waiting_gate:
            status = "waiting_gate"
        elif phase in ("blocked_budget_cap", "blocked_repair_budget_cap"):
            status = "blocked"
        elif phase in ("story_rejected", "repair_rejected", "failed") or (reg_rec and reg_rec.status == "failed"):
            status = "failed"
        elif phase in ("rendered", "ready_for_render", "review_passed", "review_max_passes_reached") or (run_dir and (run_dir / "final.mp4").is_file()):
            status = "completed"
        else:
            status = "running"
    else:
        raw_status = (trace or {}).get("status") or (reg_rec.status if reg_rec else "unknown")
        status = str(raw_status).lower()
        phase = str((reg_rec.stage if reg_rec else None) or status)
        nodes, active_node = _derive_linear_nodes(pipeline, status, events)

    if _is_stalled(status, updated_at, channel=channel, active_channels=active_channels):
        status = "stalled"

    return {
        "run_id": run_id,
        "pipeline": pipeline,
        "channel": channel,
        "universe_id": resolved_uni,
        "thread_id": run_id if pipeline == "movie" else None,
        "status": status,
        "phase": phase,
        "active_node": active_node,
        "waiting_gate": waiting_gate,
        "gate_source": gate_source,
        "checkpoint_source": checkpoint_source,
        "next_nodes": next_nodes,
        "interrupt_payload": interrupt_payload,
        "state_summary": state_summary,
        "checkpoints": checkpoints,
        "nodes": nodes,
        "review_thread": review_thread,
        "summary": summary,
        "updated_at": updated_at,
    }


def list_workflow_runs(
    *,
    channel: str | None = None,
    include_unscoped: bool = False,
    pipeline: str | None = None,
    limit: int = 50,
    movies_root: Path | None = None,
    active_channels: set[str] | None = None,
) -> list[dict[str, Any]]:
    """Merge registry, trace, and movie disk runs into one channel-scoped list."""
    want_ch = channel.strip().upper() if channel and channel.strip() else None
    want_pipe = pipeline.strip().lower() if pipeline and pipeline.strip() else None
    mroot = movies_root if movies_root is not None else DEFAULT_MOVIES_ROOT

    merged: dict[str, dict[str, Any]] = {}

    for rec in list_registry_runs():
        merged[rec.run_id] = {
            "run_id": rec.run_id,
            "pipeline": rec.pipeline,
            "channel": rec.channel.strip().upper() if rec.channel else None,
            "universe_id": (rec.result or {}).get("universe_id"),
            "status": rec.status,
            "phase": rec.stage,
            "active_node": None,
            "waiting_gate": None,
            "gate_source": None,
            "updated_at": rec.created_at,
            "summary": None,
        }

    for tr in list_run_traces(limit=max(100, limit)):
        rid = str(tr["run_id"])
        existing = merged.get(rid) or {}
        ch = tr.get("channel")
        merged[rid] = {
            "run_id": rid,
            "pipeline": tr.get("pipeline") or existing.get("pipeline") or "shorts",
            "channel": str(ch).strip().upper() if ch else existing.get("channel"),
            "universe_id": tr.get("universe_id") or existing.get("universe_id"),
            "status": tr.get("status") or existing.get("status") or "unknown",
            "phase": existing.get("phase") or tr.get("status") or "unknown",
            "active_node": existing.get("active_node"),
            "waiting_gate": existing.get("waiting_gate"),
            "gate_source": existing.get("gate_source"),
            "updated_at": tr.get("updated_at") or tr.get("started_at") or existing.get("updated_at"),
            "summary": tr.get("summary"),
        }

    if mroot.is_dir():
        try:
            for uni in sorted(mroot.iterdir()):
                if not uni.is_dir():
                    continue
                for run_dir in sorted(uni.iterdir()):
                    if not run_dir.is_dir():
                        continue
                    rid = run_dir.name
                    manifest = _safe_json_loads(run_dir / "manifest.json") or {}
                    existing = merged.get(rid) or {}
                    ch = existing.get("channel") or manifest.get("channel")
                    merged[rid] = {
                        "run_id": rid,
                        "pipeline": "movie",
                        "channel": str(ch).strip().upper() if ch else None,
                        "universe_id": uni.name,
                        "status": existing.get("status") or ("completed" if (run_dir / "final.mp4").is_file() else "unknown"),
                        "phase": manifest.get("phase") or existing.get("phase") or "intake",
                        "active_node": existing.get("active_node"),
                        "waiting_gate": existing.get("waiting_gate"),
                        "gate_source": existing.get("gate_source"),
                        "updated_at": existing.get("updated_at") or datetime.fromtimestamp(run_dir.stat().st_mtime, tz=timezone.utc).isoformat(),
                        "summary": existing.get("summary"),
                    }
        except OSError:
            pass

    items: list[dict[str, Any]] = []
    for row in merged.values():
        if want_pipe and str(row.get("pipeline") or "").lower() != want_pipe:
            continue
        row_ch = row.get("channel")
        if want_ch:
            if row_ch is None and not include_unscoped:
                continue
            if row_ch is not None and row_ch != want_ch:
                continue
        if _is_stalled(
            str(row.get("status") or ""),
            row.get("updated_at"),
            channel=row_ch,
            active_channels=active_channels,
        ):
            row["status"] = "stalled"
        items.append(row)

    items.sort(key=lambda r: str(r.get("updated_at") or ""), reverse=True)
    return items[: max(1, int(limit))]
