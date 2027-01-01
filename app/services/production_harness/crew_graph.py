"""Checkpointed Cinema Crew Graph powered by LangGraph + SqliteSaver (Phase M9a/M9b).

Uses real ``langgraph.graph.StateGraph``, ``SqliteSaver``, and ``interrupt()`` /
``Command(resume=...)`` persisted in ``output/cinema_graph.db`` so human gates
resume strictly from the saved graph checkpoint without re-running Screenwriter.
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, TypedDict

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from core.logger import get_logger
from services.cinema.casting_director import reconcile_script_cast
from services.cinema.continuity_supervisor import audit_continuity
from services.cinema.duration_budgeter import compute_budget
from services.cinema.provider_cost_gate import evaluate_movie_cost_gate
from services.cinema.shot_planner import build_shot_list
from services.observability.run_trace import emit_graph_node
from services.universe.registry import UniverseRegistry

logger = get_logger(__name__)

DEFAULT_CHECKPOINT_DB = Path("output") / "cinema_graph.db"


class MovieProductionState(TypedDict, total=False):
    run_id: str
    universe_id: str
    channel: str
    premise: str
    characters: list[str]
    outfits: dict[str, str]
    duration_sec: float
    render_mode: str
    phase: str
    active_plot_mandates: list[str]
    prior_episodes_context: str
    beat_sheet: dict[str, Any]
    shot_list: dict[str, Any]
    casting_report: dict[str, Any]
    continuity_report: dict[str, Any]
    cost_estimate: dict[str, Any]
    cost_gate_decision: dict[str, Any]
    approvals: dict[str, dict[str, Any]]
    updated_at: str


def run_keyframe_critic_loop(
    *,
    shots: list[dict[str, Any]],
    render_fn: Callable[[int, str], str],
    critic_fn: Callable[[int, str, str], dict[str, Any]],
    max_repairs: int = 2,
) -> list[dict[str, Any]]:
    """Render each keyframe and run Vision Critic with strictly bounded max_repairs retries."""
    results: list[dict[str, Any]] = []
    cap = max(0, int(max_repairs))
    for shot in shots:
        idx = int(shot.get("index", len(results)))
        prompt = str(shot.get("prompt") or "")
        attempts = 0
        image_path = ""
        verdict = "pass"
        issues: list[str] = []
        while True:
            attempts += 1
            image_path = render_fn(idx, prompt)
            review = critic_fn(idx, image_path, prompt)
            verdict = str(review.get("verdict") or "pass").lower()
            issues = [str(x) for x in (review.get("issues") or [])]
            if verdict == "pass":
                break
            if attempts > cap:
                verdict = "repair_exhausted"
                break
            prompt = str(review.get("revised_prompt") or prompt)
        results.append(
            {
                "index": idx,
                "image_path": image_path,
                "attempts": attempts,
                "final_verdict": verdict,
                "issues": issues,
                "final_prompt": prompt,
            }
        )
    return results


class CinemaCrewGraph:
    """Real LangGraph StateGraph + SqliteSaver orchestrating Cinema planning & Gate A."""

    def __init__(
        self,
        *,
        checkpoint_db: Path | str | None = None,
        registry: UniverseRegistry | None = None,
    ) -> None:
        self.db_path = Path(checkpoint_db) if checkpoint_db is not None else DEFAULT_CHECKPOINT_DB
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.registry = registry or UniverseRegistry()
        self.backend = "langgraph"

    def _gather_mandates(self, universe_id: str, plot_prompt: str | None) -> list[str]:
        mandates = [m.summary for m in self.registry.list_plot_mandates(universe_id, status="active")]
        if plot_prompt and plot_prompt.strip():
            mandates.append(plot_prompt.strip())
        return mandates

    def _build_workflow(
        self,
        *,
        writer_fn: Callable[[dict[str, Any]], dict[str, Any]] | None = None,
    ) -> StateGraph[MovieProductionState]:
        reg = self.registry

        def screenwriter(state: MovieProductionState) -> dict[str, Any]:
            rid = state.get("run_id")
            emit_graph_node(graph="CinemaCrewGraph", node="screenwriter", status="enter", phase=state.get("phase"), thread_id=rid)
            try:
                if writer_fn is not None:
                    beat_sheet = writer_fn(dict(state))
                else:
                    from services.cinema.llm_orchestrator import build_beat_sheet

                    bible = reg.load_bible(state["universe_id"])
                    dur = float(state["duration_sec"])
                    budget = compute_budget(dur, {"max_duration_seconds": max(dur, 60.0)})
                    prior = state.get("prior_episodes_context") or reg.get_recent_sequel_context(
                        state["universe_id"], limit=3
                    )
                    ep_num = reg.next_episode_number(state["universe_id"])
                    beat_sheet = build_beat_sheet(
                        premise=state["premise"],
                        budget=budget,
                        universe_id=state["universe_id"],
                        characters=state["characters"],
                        outfits=state["outfits"],
                        bible=bible,
                        plot_mandates=state.get("active_plot_mandates") or None,
                        prior_episodes_context=prior,
                        story_mode=bible.story_mode,
                        episode_number=ep_num,
                        planned_episodes=bible.planned_episodes,
                    )
                emit_graph_node(graph="CinemaCrewGraph", node="screenwriter", status="exit", phase="story_planned", thread_id=rid)
                return {
                    "beat_sheet": beat_sheet,
                    "phase": "story_planned",
                    "updated_at": datetime.now(timezone.utc).isoformat(),
                }
            except Exception as exc:
                emit_graph_node(graph="CinemaCrewGraph", node="screenwriter", status="error", thread_id=rid, detail={"error": str(exc)[:240]})
                raise

        def cast_reconcile(state: MovieProductionState) -> dict[str, Any]:
            rid = state.get("run_id")
            emit_graph_node(graph="CinemaCrewGraph", node="cast_reconcile", status="enter", phase=state.get("phase"), thread_id=rid)
            report = reconcile_script_cast(
                state["universe_id"],
                state["beat_sheet"],
                episode_ref=state["run_id"],
                registry=reg,
            )
            next_phase = "awaiting_casting" if report["paused_for_casting"] else "cast_reconciled"
            emit_graph_node(
                graph="CinemaCrewGraph",
                node="cast_reconcile",
                status="interrupt" if report["paused_for_casting"] else "exit",
                phase=next_phase,
                thread_id=rid,
            )
            return {
                "casting_report": report,
                "phase": next_phase,
                "updated_at": datetime.now(timezone.utc).isoformat(),
            }

        def route_after_cast(state: MovieProductionState) -> str:
            if (state.get("casting_report") or {}).get("paused_for_casting"):
                return END
            return "director_dp"

        def director_dp(state: MovieProductionState) -> dict[str, Any]:
            rid = state.get("run_id")
            emit_graph_node(graph="CinemaCrewGraph", node="director_dp", status="enter", phase=state.get("phase"), thread_id=rid)
            dur = float(state["duration_sec"])
            budget = compute_budget(dur, {"max_duration_seconds": max(dur, 60.0)})
            out = build_shot_list(budget, state["beat_sheet"])
            emit_graph_node(graph="CinemaCrewGraph", node="director_dp", status="exit", phase="shots_planned", thread_id=rid)
            return {"shot_list": out}

        def script_supervisor(state: MovieProductionState) -> dict[str, Any]:
            rid = state.get("run_id")
            emit_graph_node(graph="CinemaCrewGraph", node="script_supervisor", status="enter", phase=state.get("phase"), thread_id=rid)
            uid = state["universe_id"]
            statuses: dict[str, str] = {}
            pinned: list[str] = []
            for cid in reg.list_characters(uid):
                sheet = reg.load_character(uid, cid)
                statuses[cid] = sheet.cast_status
                if sheet.pinned and sheet.authority == "creator":
                    pinned.append(cid)
            report = audit_continuity(
                beat_sheet=state["beat_sheet"],
                shot_list=state["shot_list"],
                outfits=state["outfits"],
                character_statuses=statuses,
                pinned_characters=pinned,
                plot_mandates=state.get("active_plot_mandates") or None,
            )
            emit_graph_node(graph="CinemaCrewGraph", node="script_supervisor", status="exit", phase="continuity_checked", thread_id=rid)
            return {"continuity_report": report}

        def cost_gate(state: MovieProductionState) -> dict[str, Any]:
            rid = state.get("run_id")
            emit_graph_node(graph="CinemaCrewGraph", node="cost_gate", status="enter", phase=state.get("phase"), thread_id=rid)
            decision = evaluate_movie_cost_gate(
                duration_sec=float(state["duration_sec"]),
                scene_count=len((state.get("beat_sheet") or {}).get("scenes") or []) or 1,
                render_mode=str(state.get("render_mode") or "hybrid"),
            )
            next_phase = "awaiting_story_approval" if decision.within_cap else "blocked_budget_cap"
            emit_graph_node(
                graph="CinemaCrewGraph",
                node="cost_gate",
                status="exit" if decision.within_cap else "error",
                phase=next_phase,
                thread_id=rid,
            )
            return {
                "cost_estimate": decision.breakdown,
                "cost_gate_decision": decision.to_dict(),
                "phase": next_phase,
                "updated_at": datetime.now(timezone.utc).isoformat(),
            }

        def route_after_cost(state: MovieProductionState) -> str:
            if state.get("phase") == "blocked_budget_cap":
                return END
            return "human_story_approval"

        def human_story_approval(state: MovieProductionState) -> dict[str, Any]:
            rid = state.get("run_id")
            emit_graph_node(graph="CinemaCrewGraph", node="human_story_approval", status="interrupt", phase="awaiting_story_approval", thread_id=rid)
            decision = interrupt(
                {
                    "gate": "Story",
                    "run_id": state["run_id"],
                    "cost_estimate": state.get("cost_estimate"),
                    "warnings": (state.get("continuity_report") or {}).get("warnings") or [],
                }
            )
            approved = bool((decision or {}).get("approved", False))
            note = str((decision or {}).get("note") or "")
            approvals = dict(state.get("approvals") or {})
            approvals["Story"] = {
                "status": "approved" if approved else "rejected",
                "note": note,
                "at": datetime.now(timezone.utc).isoformat(),
            }
            next_phase = "ready_for_render" if approved else "story_rejected"
            emit_graph_node(
                graph="CinemaCrewGraph",
                node="human_story_approval",
                status="exit" if approved else "error",
                phase=next_phase,
                thread_id=rid,
            )
            return {
                "approvals": approvals,
                "phase": next_phase,
                "updated_at": datetime.now(timezone.utc).isoformat(),
            }

        builder = StateGraph(MovieProductionState)
        builder.add_node("screenwriter", screenwriter)
        builder.add_node("cast_reconcile", cast_reconcile)
        builder.add_node("director_dp", director_dp)
        builder.add_node("script_supervisor", script_supervisor)
        builder.add_node("cost_gate", cost_gate)
        builder.add_node("human_story_approval", human_story_approval)

        builder.add_edge(START, "screenwriter")
        builder.add_edge("screenwriter", "cast_reconcile")
        builder.add_conditional_edges("cast_reconcile", route_after_cast, [END, "director_dp"])
        builder.add_edge("director_dp", "script_supervisor")
        builder.add_edge("script_supervisor", "cost_gate")
        builder.add_conditional_edges("cost_gate", route_after_cost, [END, "human_story_approval"])
        builder.add_edge("human_story_approval", END)
        return builder

    def start(
        self,
        *,
        run_id: str,
        universe_id: str,
        premise: str,
        characters: list[str],
        outfits: dict[str, str],
        duration_sec: float,
        render_mode: str = "hybrid",
        channel: str | None = None,
        plot_prompt: str | None = None,
        prior_episodes_context: str | None = None,
        writer_fn: Callable[[dict[str, Any]], dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """Run graph until cast pause, budget block, or LangGraph human Gate A interrupt()."""
        mandates = self._gather_mandates(universe_id, plot_prompt)
        prior = (
            prior_episodes_context
            if prior_episodes_context is not None
            else self.registry.get_recent_sequel_context(universe_id, limit=3)
        )
        initial: MovieProductionState = {
            "run_id": run_id,
            "universe_id": universe_id,
            "channel": (channel or "").strip().upper(),
            "premise": premise,
            "characters": list(characters),
            "outfits": dict(outfits),
            "duration_sec": float(duration_sec),
            "render_mode": render_mode,
            "phase": "intake",
            "active_plot_mandates": mandates,
            "prior_episodes_context": prior,
            "approvals": {},
        }
        config: Any = {"configurable": {"thread_id": run_id}}
        with SqliteSaver.from_conn_string(str(self.db_path)) as checkpointer:
            compiled = self._build_workflow(writer_fn=writer_fn).compile(checkpointer=checkpointer)
            result = compiled.invoke(initial, config=config)
        return dict(result)

    def resume_after_story_approval(
        self,
        run_id: str,
        *,
        approved: bool,
        note: str = "",
    ) -> dict[str, Any]:
        """Resume interrupted LangGraph thread strictly from SqliteSaver checkpoint."""
        config: Any = {"configurable": {"thread_id": run_id}}
        with SqliteSaver.from_conn_string(str(self.db_path)) as checkpointer:
            compiled = self._build_workflow().compile(checkpointer=checkpointer)
            snapshot = compiled.get_state(config)
            if not snapshot or not snapshot.values:
                raise KeyError(f"no checkpoint for run_id={run_id}")
            result = compiled.invoke(Command(resume={"approved": approved, "note": note}), config=config)
        return dict(result)
