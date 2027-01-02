"""Bounded outer LangGraph Director Review & Selective Re-Edit Loop (GPU OFF during critique)."""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, TypedDict

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from core.logger import get_logger
from services.cinema.director_critic import critique_movie_render
from services.cinema.edit_notes import action_to_task_type, build_timeline_map
from services.cinema.ffmpeg_patcher import apply_cpu_edit_notes
from services.cinema.provider_cost_gate import evaluate_movie_cost_gate
from services.compute_hub.models import HubJob
from services.observability.run_trace import emit_graph_node

logger = get_logger(__name__)
DEFAULT_REVIEW_DB = Path("output") / "cinema_graph.db"


class DirectorReviewState(TypedDict, total=False):
    run_id: str
    run_dir: str
    clips_dir: str
    video_path: str
    beat_sheet: dict[str, Any]
    shot_list: dict[str, Any]
    timeline_map: list[dict[str, Any]]
    pass_index: int
    max_review_passes: int
    auto_reedit_gpu: bool
    compute_provider: str
    draft_resolution: str
    lipsync_pending_shots: list[int]
    verdict: str
    cpu_notes: list[dict[str, Any]]
    gpu_notes: list[dict[str, Any]]
    dirty_shots: list[int]
    patched_cpu_shots: list[int]
    repair_cost_gate: dict[str, Any]
    repair_approvals: list[dict[str, Any]]
    phase: str
    updated_at: str


def _jobs_from_gpu_notes(gpu_notes: list[dict[str, Any]]) -> list[HubJob]:
    return [
        HubJob(
            job_id=f"rep-{int(n.get('shot_index', 0))}-{idx}",
            project="clawupload",
            task_type=action_to_task_type(str(n.get("action") or "comfy_clip")),
            inputs={"shot_index": int(n.get("shot_index", 0)), "prompt_patch": n.get("prompt_patch") or ""},
        )
        for idx, n in enumerate(gpu_notes)
    ]


class CinemaReviewLoop:
    """SQLite-checkpointed outer review/repair loop wrapping the deterministic movie renderer."""

    def __init__(self, *, checkpoint_db: Path | str | None = None) -> None:
        self.db_path = Path(checkpoint_db) if checkpoint_db is not None else DEFAULT_REVIEW_DB
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

    def _build_graph(
        self,
        *,
        critic_fn: Callable[[dict[str, Any]], dict[str, Any]] | None = None,
        rerender_fn: Callable[[list[int], list[dict[str, Any]]], str] | None = None,
    ) -> StateGraph[DirectorReviewState]:
        def critic(state: DirectorReviewState) -> dict[str, Any]:
            tid = f"{state.get('run_id', '')}:review"
            emit_graph_node(graph="CinemaReviewLoop", node="critic", status="enter", phase=state.get("phase"), thread_id=tid)
            next_pass = int(state.get("pass_index", 0)) + 1
            tmap = state.get("timeline_map") or build_timeline_map(state.get("shot_list"))
            plan = critique_movie_render(
                run_dir=state["run_dir"],
                video_path=state.get("video_path", ""),
                beat_sheet=state.get("beat_sheet") or {},
                shot_list=state.get("shot_list") or {},
                timeline_map=tmap,
                pass_index=next_pass,
                critic_fn=critic_fn,
                extract_frames=critic_fn is None,
                lipsync_pending_shots=state.get("lipsync_pending_shots") or None,
            )
            emit_graph_node(graph="CinemaReviewLoop", node="critic", status="exit", phase="critiqued", thread_id=tid)
            return {
                "pass_index": next_pass,
                "timeline_map": tmap,
                "verdict": plan.verdict,
                "cpu_notes": [n.to_dict() for n in plan.cpu_notes],
                "gpu_notes": [n.to_dict() for n in plan.gpu_notes],
                "dirty_shots": list(plan.dirty_shots),
                "phase": "critiqued",
                "updated_at": datetime.now(timezone.utc).isoformat(),
            }

        def route_after_critic(state: DirectorReviewState) -> str:
            verdict = str(state.get("verdict") or "pass")
            has_edits = bool(state.get("cpu_notes") or state.get("gpu_notes"))
            if verdict == "pass" or not has_edits:
                return "mark_passed"
            if int(state.get("pass_index", 0)) > int(state.get("max_review_passes", 2)):
                return "mark_max_passes"
            return "apply_cpu_patches"

        def mark_passed(state: DirectorReviewState) -> dict[str, Any]:
            emit_graph_node(graph="CinemaReviewLoop", node="mark_passed", status="exit", phase="review_passed", thread_id=f"{state.get('run_id', '')}:review")
            return {"phase": "review_passed", "updated_at": datetime.now(timezone.utc).isoformat()}

        def mark_max_passes(state: DirectorReviewState) -> dict[str, Any]:
            emit_graph_node(graph="CinemaReviewLoop", node="mark_max_passes", status="exit", phase="review_max_passes_reached", thread_id=f"{state.get('run_id', '')}:review")
            return {"phase": "review_max_passes_reached", "updated_at": datetime.now(timezone.utc).isoformat()}

        def apply_cpu_patches(state: DirectorReviewState) -> dict[str, Any]:
            tid = f"{state.get('run_id', '')}:review"
            emit_graph_node(graph="CinemaReviewLoop", node="apply_cpu_patches", status="enter", phase=state.get("phase"), thread_id=tid)
            clips_dir = str(state.get("clips_dir") or "")
            patched: list[int] = []
            if clips_dir and os.path.isdir(clips_dir) and state.get("cpu_notes"):
                patched = apply_cpu_edit_notes(clips_dir, list(state.get("cpu_notes") or []))
            emit_graph_node(graph="CinemaReviewLoop", node="apply_cpu_patches", status="exit", phase="cpu_patched", thread_id=tid)
            return {"patched_cpu_shots": patched, "phase": "cpu_patched"}

        def gpu_cost_gate(state: DirectorReviewState) -> dict[str, Any]:
            tid = f"{state.get('run_id', '')}:review"
            emit_graph_node(graph="CinemaReviewLoop", node="gpu_cost_gate", status="enter", phase=state.get("phase"), thread_id=tid)
            gpu_notes = list(state.get("gpu_notes") or [])
            if not gpu_notes:
                emit_graph_node(graph="CinemaReviewLoop", node="gpu_cost_gate", status="exit", phase="cpu_only_complete", thread_id=tid)
                return {"repair_cost_gate": {}, "phase": "cpu_only_complete"}
            jobs = _jobs_from_gpu_notes(gpu_notes)
            decision = evaluate_movie_cost_gate(
                duration_sec=len(gpu_notes) * 5.0,
                scene_count=max(1, len(gpu_notes)),
                render_mode="hybrid",
                resolution=str(state.get("draft_resolution") or "480p"),
                compute_provider=state.get("compute_provider") or None,
                repair_jobs=jobs,
            )
            next_phase = "awaiting_repair_approval" if decision.within_cap else "blocked_repair_budget_cap"
            emit_graph_node(graph="CinemaReviewLoop", node="gpu_cost_gate", status="exit" if decision.within_cap else "error", phase=next_phase, thread_id=tid)
            return {
                "repair_cost_gate": decision.to_dict(),
                "phase": next_phase,
            }

        def route_after_gate(state: DirectorReviewState) -> str:
            if not state.get("gpu_notes"):
                return END
            if state.get("phase") == "blocked_repair_budget_cap":
                return END
            if state.get("auto_reedit_gpu"):
                return "rerender_dirty_shots"
            return "human_repair_approval"

        def human_repair_approval(state: DirectorReviewState) -> dict[str, Any]:
            tid = f"{state.get('run_id', '')}:review"
            emit_graph_node(graph="CinemaReviewLoop", node="human_repair_approval", status="interrupt", phase="awaiting_repair_approval", thread_id=tid)
            decision = interrupt(
                {
                    "gate": "Repair",
                    "run_id": state["run_id"],
                    "pass_index": state.get("pass_index", 1),
                    "dirty_shots": state.get("dirty_shots") or [],
                    "gpu_notes": state.get("gpu_notes") or [],
                    "repair_cost_gate": state.get("repair_cost_gate") or {},
                }
            )
            approved = bool((decision or {}).get("approved", False))
            note = str((decision or {}).get("note") or "")
            hist = list(state.get("repair_approvals") or [])
            hist.append(
                {
                    "pass_index": state.get("pass_index", 1),
                    "approved": approved,
                    "note": note,
                    "at": datetime.now(timezone.utc).isoformat(),
                }
            )
            next_phase = "repair_approved" if approved else "repair_rejected"
            emit_graph_node(graph="CinemaReviewLoop", node="human_repair_approval", status="exit" if approved else "error", phase=next_phase, thread_id=tid)
            return {
                "repair_approvals": hist,
                "phase": next_phase,
            }

        def route_after_approval(state: DirectorReviewState) -> str:
            return "rerender_dirty_shots" if state.get("phase") == "repair_approved" else END

        def rerender_dirty_shots(state: DirectorReviewState) -> dict[str, Any]:
            tid = f"{state.get('run_id', '')}:review"
            emit_graph_node(graph="CinemaReviewLoop", node="rerender_dirty_shots", status="enter", phase=state.get("phase"), thread_id=tid)
            dirty = list(state.get("dirty_shots") or [])
            gpu_notes = list(state.get("gpu_notes") or [])
            new_video = str(state.get("video_path") or "")
            if rerender_fn is not None:
                new_video = rerender_fn(dirty, gpu_notes)
            out_dir = Path(state["run_dir"])
            (out_dir / "repair_manifest.json").write_text(
                json.dumps(
                    {
                        "pass_index": state.get("pass_index", 1),
                        "dirty_shots": dirty,
                        "gpu_notes": gpu_notes,
                        "video_path": new_video,
                        "updated_at": datetime.now(timezone.utc).isoformat(),
                    },
                    indent=2,
                ),
                encoding="utf-8",
            )
            emit_graph_node(graph="CinemaReviewLoop", node="rerender_dirty_shots", status="exit", phase="rerendered", thread_id=tid)
            return {"video_path": new_video, "phase": "rerendered"}

        def route_after_rerender(state: DirectorReviewState) -> str:
            if int(state.get("pass_index", 0)) >= int(state.get("max_review_passes", 2)):
                return "mark_max_passes"
            return "critic"

        builder = StateGraph(DirectorReviewState)
        builder.add_node("critic", critic)
        builder.add_node("mark_passed", mark_passed)
        builder.add_node("mark_max_passes", mark_max_passes)
        builder.add_node("apply_cpu_patches", apply_cpu_patches)
        builder.add_node("gpu_cost_gate", gpu_cost_gate)
        builder.add_node("human_repair_approval", human_repair_approval)
        builder.add_node("rerender_dirty_shots", rerender_dirty_shots)

        builder.add_edge(START, "critic")
        builder.add_conditional_edges("critic", route_after_critic, ["mark_passed", "mark_max_passes", "apply_cpu_patches"])
        builder.add_edge("mark_passed", END)
        builder.add_edge("mark_max_passes", END)
        builder.add_edge("apply_cpu_patches", "gpu_cost_gate")
        builder.add_conditional_edges("gpu_cost_gate", route_after_gate, [END, "rerender_dirty_shots", "human_repair_approval"])
        builder.add_conditional_edges("human_repair_approval", route_after_approval, [END, "rerender_dirty_shots"])
        builder.add_conditional_edges("rerender_dirty_shots", route_after_rerender, ["mark_max_passes", "critic"])
        return builder

    def start(
        self,
        *,
        run_id: str,
        run_dir: str,
        video_path: str,
        beat_sheet: dict[str, Any],
        shot_list: dict[str, Any],
        clips_dir: str = "",
        auto_reedit_gpu: bool = False,
        max_review_passes: int = 2,
        compute_provider: str = "runpod",
        draft_resolution: str = "480p",
        lipsync_pending_shots: list[int] | None = None,
        critic_fn: Callable[[dict[str, Any]], dict[str, Any]] | None = None,
        rerender_fn: Callable[[list[int], list[dict[str, Any]]], str] | None = None,
    ) -> dict[str, Any]:
        initial: DirectorReviewState = {
            "run_id": run_id,
            "run_dir": run_dir,
            "clips_dir": clips_dir,
            "video_path": video_path,
            "beat_sheet": beat_sheet,
            "shot_list": shot_list,
            "pass_index": 0,
            "max_review_passes": max(0, int(max_review_passes)),
            "auto_reedit_gpu": bool(auto_reedit_gpu),
            "compute_provider": compute_provider,
            "draft_resolution": draft_resolution,
            "lipsync_pending_shots": list(lipsync_pending_shots or []),
            "repair_approvals": [],
            "phase": "review_start",
        }
        config: Any = {"configurable": {"thread_id": f"{run_id}:review"}}
        with SqliteSaver.from_conn_string(str(self.db_path)) as checkpointer:
            compiled = self._build_graph(critic_fn=critic_fn, rerender_fn=rerender_fn).compile(checkpointer=checkpointer)
            result = compiled.invoke(initial, config=config)
        return dict(result)

    def resume_after_repair_approval(
        self,
        run_id: str,
        *,
        approved: bool,
        note: str = "",
        critic_fn: Callable[[dict[str, Any]], dict[str, Any]] | None = None,
        rerender_fn: Callable[[list[int], list[dict[str, Any]]], str] | None = None,
    ) -> dict[str, Any]:
        config: Any = {"configurable": {"thread_id": f"{run_id}:review"}}
        with SqliteSaver.from_conn_string(str(self.db_path)) as checkpointer:
            compiled = self._build_graph(critic_fn=critic_fn, rerender_fn=rerender_fn).compile(checkpointer=checkpointer)
            snapshot = compiled.get_state(config)
            if not snapshot or not snapshot.values:
                raise KeyError(f"no review checkpoint for run_id={run_id}")
            result = compiled.invoke(Command(resume={"approved": approved, "note": note}), config=config)
        return dict(result)
