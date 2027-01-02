from __future__ import annotations

import json
import os
import tempfile
from datetime import datetime, timezone
from typing import Any, Protocol

from core.logger import get_logger
from services.cinema.assembly_mode import assembly_mode_for_voice_plan
from services.cinema.continuity_supervisor import audit_continuity
from services.cinema.cost_estimator import (
    MovieSpendLedger,
    resolve_max_movie_cost_usd,
)
from services.cinema.duration_budgeter import compute_budget
from services.cinema.llm_orchestrator import build_beat_sheet
from services.cinema.movie_assembler import compose_movie_mp4
from services.cinema.provider_cost_gate import evaluate_movie_cost_gate
from services.cinema.scene_state import build_scene_state_ledger
from services.cinema.sequel_memory import record_completed_episode
from services.cinema.shot_planner import build_shot_list
from services.compute_hub.client import ComputeHubClient, should_route_to_hub
from services.observability.run_trace import bind_run_trace
from services.production_harness.approvals import configure_approvals_for_continuity, render_allowed
from services.production_harness.capability_resolver import CapabilityResolver
from services.production_harness.continuity_profile import ContinuityProfile
from services.production_harness.manifest import build_production_manifest
from services.studio_media.router import resolve_visual_backend
from services.video.openrouter_video_generator import I2VRejectedError, resolve_video_model
from services.production_harness.qc.repair import RepairBudget, attempt_shot_repair
from services.production_harness.qc.runtime_qc import run_master_qc, run_planning_qc
from services.production_harness.qc.shot_reviewer import review_shot_plan
from services.production_harness.screenplay import beat_sheet_to_screenplay_md
from services.studio_catalog.api import (
    cinema_catalog_enabled,
    cinema_catalog_session,
    get_studio_catalog,
)
from services.universe.registry import UniverseRegistry
from services.universe.voice_fallback_resolver import resolve_voice_plan
from utils.checkpoint import PipelineCheckpoint, save_checkpoint

logger = get_logger(__name__)


def _atomic_write_json(path: str, payload: Any) -> None:
    parent = os.path.dirname(path) or "."
    os.makedirs(parent, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".mv_", suffix=".tmp", dir=parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_name, path)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


class MoviePipelineLike(Protocol):
    config: dict
    universe_id: str
    premise: str
    channel: str
    characters: list[str]
    outfits: dict[str, str]
    series_id: str | None
    review_only: bool
    dry_run: bool
    profile: str
    run_id: str


class ProductionDirector:
    """Stage-gated movie harness orchestrator (planning → approvals → render)."""

    def __init__(self, pipeline: MoviePipelineLike):
        self.pipeline = pipeline

    @property
    def out_dir(self) -> str:
        p = self.pipeline
        return os.path.join("output", "movies", p.universe_id, p.run_id)

    def execute(self, *, resume: bool = False) -> None:
        profile = ContinuityProfile.from_env()
        plan = CapabilityResolver(profile).resolve()
        for warning in plan.warnings[:3]:
            logger.warning("Continuity pairing: %s", warning)

        with bind_run_trace(
            self.pipeline.run_id,
            pipeline="movie",
            channel=self.pipeline.channel,
            universe_id=self.pipeline.universe_id,
            config_snapshot={
                "profile": self.pipeline.profile,
                "continuity_mode": profile.mode,
                "effective_backend": plan.effective_backend,
                "render_mode": self.pipeline.config.get("render_mode", "hybrid"),
            },
        ):
            if resume:
                self._resume_render(profile, plan)
                return

            self._run_planning(profile)
            if self.pipeline.review_only or self.pipeline.dry_run:
                logger.info("Stopping after planning (review_only=%s)", self.pipeline.review_only)
                return
            self._attempt_render(profile, plan)

    def _resume_render(self, profile: ContinuityProfile, plan: Any) -> None:
        out_dir = self.out_dir
        beat_path = os.path.join(out_dir, "beat_sheet.json")
        if not os.path.isfile(beat_path):
            logger.error("Resume failed: missing %s", beat_path)
            return
        save_checkpoint(
            PipelineCheckpoint(
                pipeline_type="movie",
                topic=self.pipeline.premise[:200],
                channel=self.pipeline.channel,
                universe_id=self.pipeline.universe_id,
                movie_run_id=self.pipeline.run_id,
                beat_sheet_path=beat_path,
                shot_list_path=os.path.join(out_dir, "shot_list.json"),
                approvals_path=os.path.join(out_dir, "approvals.json"),
                current_stage="render",
                completed_stages=["planning", "resume"],
            )
        )
        self._attempt_render(profile, plan)

    def _run_planning(self, profile: ContinuityProfile) -> None:
        p = self.pipeline
        reg = UniverseRegistry()
        bible = reg.load_bible(p.universe_id)
        if bible.story_mode in ("standalone", "limited_series") and bible.universe_status == "completed":
            raise ValueError(
                f"Universe '{p.universe_id}' is completed ({bible.story_mode}); "
                "extend planned_episodes to start another episode."
            )
        reg.sync_to_catalog(p.universe_id)
        sheets = [reg.load_character(p.universe_id, c) for c in p.characters]
        episode_number = reg.next_episode_number(p.universe_id, series_id=p.series_id)
        prior_context = reg.get_recent_sequel_context(p.universe_id, limit=3, series_id=p.series_id)

        voice_plan = resolve_voice_plan(sheets)
        assembly = assembly_mode_for_voice_plan(voice_plan.mode)

        duration = float(p.config.get("duration_budget_sec", 180))
        budget = compute_budget(duration, p.config)
        aspect = p.config.get("aspect_ratio") or bible.default_aspect_ratio
        out_dir = self.out_dir
        os.makedirs(out_dir, exist_ok=True)

        # Gather active creator plot mandates + optional episode plot_prompt
        mandates = [m.summary for m in reg.list_plot_mandates(p.universe_id, status="active")]
        ep_plot = getattr(p, "plot_prompt", None) or p.config.get("plot_prompt")
        if ep_plot and str(ep_plot).strip():
            mandates.append(str(ep_plot).strip())

        from core.state import state

        use_langgraph = bool(state.get("cinema.use_langgraph_crew", False))
        render_mode = str(
            p.config.get("render_mode") or state.get("cinema.render_mode", "hybrid") or "hybrid"
        ).strip().lower()

        if use_langgraph:
            from services.production_harness.crew_graph import CinemaCrewGraph

            logger.info("Using checkpointed LangGraph Cinema Crew Graph (run_id=%s)", p.run_id)
            graph_out = CinemaCrewGraph(registry=reg).start(
                run_id=p.run_id,
                universe_id=p.universe_id,
                channel=p.channel,
                premise=p.premise,
                characters=p.characters,
                outfits=p.outfits,
                duration_sec=duration,
                render_mode=render_mode,
                plot_prompt=str(ep_plot).strip() if ep_plot and str(ep_plot).strip() else None,
                prior_episodes_context=prior_context,
            )
            beat_sheet = graph_out.get("beat_sheet") or {}
            shot_list = graph_out.get("shot_list") or build_shot_list(budget, beat_sheet)
            continuity = graph_out.get("continuity_report") or audit_continuity(
                beat_sheet=beat_sheet,
                shot_list=shot_list,
                outfits=p.outfits,
            )
            if graph_out.get("casting_report"):
                with open(os.path.join(out_dir, "casting_report.json"), "w", encoding="utf-8") as f:
                    json.dump(graph_out["casting_report"], f, indent=2)
        else:
            beat_sheet = build_beat_sheet(
                premise=p.premise,
                budget=budget,
                universe_id=p.universe_id,
                characters=p.characters,
                outfits=p.outfits,
                bible=bible,
                series_id=p.series_id,
                plot_mandates=mandates or None,
                prior_episodes_context=prior_context,
                story_mode=bible.story_mode,
                episode_number=episode_number,
                planned_episodes=bible.planned_episodes,
            )
            shot_list = build_shot_list(budget, beat_sheet)
            char_statuses = {sheet.id: sheet.cast_status for sheet in sheets}
            pinned_chars = [sheet.id for sheet in sheets if sheet.pinned and sheet.authority == "creator"]
            continuity = audit_continuity(
                beat_sheet=beat_sheet,
                shot_list=shot_list,
                outfits=p.outfits,
                character_statuses=char_statuses,
                pinned_characters=pinned_chars,
                plot_mandates=mandates or None,
            )
        shot_review = review_shot_plan(shot_list)
        qc_report = run_planning_qc(
            budget=budget, beat_sheet=beat_sheet, shot_list=shot_list, continuity=continuity
        )
        if shot_review.get("hints"):
            qc_report.setdefault("issues", []).extend(
                [{"severity": "info", "code": "shot_hint", "message": h.get("hint", "")} for h in shot_review["hints"][:5]]
            )
        repair_budget = RepairBudget()
        repairs = []
        for issue in list(qc_report.get("issues") or []):
            if issue.get("severity") in ("error", "warning"):
                repairs.append(
                    attempt_shot_repair(shot_index=0, issue=issue, budget=repair_budget)
                )
        if repairs:
            qc_report["repairs"] = repairs

        manifest = {
            "run_id": p.run_id,
            "universe_id": p.universe_id,
            "channel": p.channel,
            "story_mode": bible.story_mode,
            "episode_number": episode_number,
            "planned_episodes": bible.planned_episodes,
            "release_state": "draft",
            "profile": p.profile,
            "characters": list(p.characters),
            "outfits": dict(p.outfits),
            "aspect_ratio": aspect,
            "render_mode": render_mode,
            "voice_mode": voice_plan.mode,
            "fallback_reason": voice_plan.fallback_reason,
            "assembly_mode": assembly,
            "continuity_status": continuity["status"],
            "continuity_warnings": continuity.get("warnings") or [],
            "plot_mandates_applied": mandates,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }

        _atomic_write_json(os.path.join(out_dir, "beat_sheet.json"), beat_sheet)
        scene_state_ledger = build_scene_state_ledger(
            beat_sheet,
            characters={s.id: s for s in sheets},
        )
        _atomic_write_json(os.path.join(out_dir, "scene_state_ledger.json"), scene_state_ledger)
        _atomic_write_json(os.path.join(out_dir, "shot_list.json"), shot_list)
        _atomic_write_json(os.path.join(out_dir, "continuity_report.json"), continuity)
        _atomic_write_json(os.path.join(out_dir, "manifest.json"), manifest)
        _atomic_write_json(os.path.join(out_dir, "qc_report.json"), qc_report)
        screenplay_md = beat_sheet_to_screenplay_md(beat_sheet, title=p.premise[:80] or "Episode")
        with open(os.path.join(out_dir, "screenplay.md"), "w", encoding="utf-8") as f:
            f.write(screenplay_md)

        production_manifest = build_production_manifest(
            run_id=p.run_id,
            universe_id=p.universe_id,
            out_dir=out_dir,
            beat_sheet=beat_sheet,
            shot_list=shot_list,
            continuity=continuity,
            qc_report=qc_report,
        )
        with open(os.path.join(out_dir, "production_manifest.json"), "w", encoding="utf-8") as f:
            json.dump(production_manifest, f, indent=2)

        has_refs = any(sheet.reference_images for sheet in sheets)
        configure_approvals_for_continuity(
            out_dir,
            continuity_mode=profile.mode,
            require_story=profile.require_script_approval,
            require_keyframe=profile.require_keyframe_approval,
            has_yaml_refs=bool(has_refs),
        )

        with cinema_catalog_session(
            universe_id=p.universe_id,
            profile=p.profile,
            premise=p.premise,
            aspect_ratio=aspect,
            duration_budget_sec=duration,
            channel=p.channel,
            series_id=p.series_id,
            run_id=p.run_id,
        ):
            if cinema_catalog_enabled():
                catalog = get_studio_catalog()
                for kind, payload in (
                    ("beat_sheet", beat_sheet),
                    ("shot_list", shot_list),
                    ("continuity_report", continuity),
                ):
                    catalog.cinema_generations.add_planning_artifact(
                        run_id=p.run_id, universe_id=p.universe_id, kind=kind, payload=payload
                    )

        logger.info(
            "Movie run %s universe=%s assembly=%s voice=%s continuity=%s",
            p.run_id,
            p.universe_id,
            assembly,
            voice_plan.mode,
            continuity["status"],
        )

        save_checkpoint(
            PipelineCheckpoint(
                pipeline_type="movie",
                topic=p.premise[:200],
                channel=p.channel,
                universe_id=p.universe_id,
                movie_run_id=p.run_id,
                beat_sheet_path=os.path.join(out_dir, "beat_sheet.json"),
                shot_list_path=os.path.join(out_dir, "shot_list.json"),
                approvals_path=os.path.join(out_dir, "approvals.json"),
                current_stage="story_approval",
                completed_stages=["planning"],
            )
        )

        self._continuity = continuity
        self._qc_report = qc_report
        self._beat_sheet = beat_sheet
        self._shot_list = shot_list
        self._manifest = manifest
        self._sheets = sheets
        self._aspect = aspect
        self._bible = bible

    def _attempt_render(self, profile: ContinuityProfile, plan: Any) -> None:
        out_dir = self.out_dir
        if not hasattr(self, "_beat_sheet"):
            with open(os.path.join(out_dir, "beat_sheet.json"), encoding="utf-8") as f:
                beat_sheet = json.load(f)
            with open(os.path.join(out_dir, "shot_list.json"), encoding="utf-8") as f:
                shot_list = json.load(f)
            with open(os.path.join(out_dir, "continuity_report.json"), encoding="utf-8") as f:
                continuity = json.load(f)
            with open(os.path.join(out_dir, "qc_report.json"), encoding="utf-8") as f:
                qc_report = json.load(f)
            with open(os.path.join(out_dir, "manifest.json"), encoding="utf-8") as f:
                manifest = json.load(f)
            reg = UniverseRegistry()
            bible = reg.load_bible(self.pipeline.universe_id)
            sheets = [reg.load_character(self.pipeline.universe_id, c) for c in self.pipeline.characters]
            aspect = manifest.get("aspect_ratio") or self.pipeline.config.get("aspect_ratio")
        else:
            beat_sheet = self._beat_sheet
            shot_list = self._shot_list
            continuity = self._continuity
            qc_report = self._qc_report
            manifest = self._manifest
            sheets = self._sheets
            aspect = self._aspect
            bible = self._bible

        if continuity["status"] != "pass":
            logger.error("Continuity failed; aborting render")
            return
        if qc_report.get("status") == "fail":
            logger.error("Planning QC failed; aborting render")
            return

        if not plan.can_start_render:
            logger.error("Render blocked by capability pairing: %s", plan.blocked_reason)
            manifest["blocked_reason"] = plan.blocked_reason or "capability_pairing"
            with open(os.path.join(out_dir, "manifest.json"), "w", encoding="utf-8") as f:
                json.dump(manifest, f, indent=2)
            return

        allowed, block_reason = render_allowed(out_dir, require_story=profile.require_script_approval)
        if not allowed:
            logger.error("Render blocked: %s (approve via CLI or API)", block_reason)
            manifest["blocked_reason"] = block_reason
            with open(os.path.join(out_dir, "manifest.json"), "w", encoding="utf-8") as f:
                json.dump(manifest, f, indent=2)
            return

        p = self.pipeline
        from core.state import state

        reg = UniverseRegistry()
        temp_root = os.path.join("temp", "movies", p.run_id)
        video_cfg = dict(p.config)
        video_cfg.setdefault("aspect_ratio", aspect)
        render_mode = str(
            video_cfg.get("render_mode") or state.get("cinema.render_mode", "hybrid") or "hybrid"
        ).strip().lower()
        video_cfg["render_mode"] = render_mode
        video_cfg.setdefault("allow_t2v_fallback", bool(state.get("cinema.allow_t2v_fallback", False)))
        video_cfg.setdefault("lipsync_failover_model", str(state.get("cinema.lipsync_failover_model") or ""))
        video_model_id = str(video_cfg.get("video_model") or resolve_video_model())
        max_cap_usd = resolve_max_movie_cost_usd(video_cfg.get("max_movie_cost_usd"))

        hb = ComputeHubClient().read_heartbeat()
        hub_lipsync_live = (
            should_route_to_hub("musetalk_lipsync")
            and hb.online
            and (not hb.capabilities or "musetalk_lipsync" in hb.capabilities)
            and hb.profile != "free_tpu_v5e1"
        )
        gate = evaluate_movie_cost_gate(
            duration_sec=float(p.config.get("duration_budget_sec", 180)),
            scene_count=len(beat_sheet.get("scenes") or []) or 1,
            render_mode=render_mode,
            resolution=str(video_cfg.get("video_resolution") or state.get("cinema.draft_resolution", "480p") or "480p"),
            hub_online_lipsync=hub_lipsync_live,
            video_model=video_model_id,
            max_movie_cost_usd=max_cap_usd,
        )
        manifest["cost_estimate"] = gate.breakdown
        manifest["cost_gate"] = gate.to_dict()
        manifest["render_mode"] = render_mode

        if (
            not gate.within_cap
            and gate.provider in ("openrouter", "runpod", "colab_hub")
            and not bool(video_cfg.get("override_budget_cap", False))
        ):
            logger.error(
                "Movie run blocked by %s budget cap: est=$%.2f > cap=$%.2f (%s)",
                gate.provider,
                gate.estimated_usd,
                gate.cap_usd,
                gate.reason,
            )
            manifest["blocked_reason"] = "blocked_budget_cap"
            with open(os.path.join(out_dir, "manifest.json"), "w", encoding="utf-8") as f:
                json.dump(manifest, f, indent=2)
            return

        spend_ledger = MovieSpendLedger(
            os.path.join(out_dir, "spend_ledger.json"),
            max_movie_cost_usd=max_cap_usd,
        )
        report_out: dict[str, Any] = {}
        visual_backend = resolve_visual_backend(plan.effective_backend)
        uni_base = reg.universe_path(p.universe_id)
        char_refs: dict[str, list[str]] = {
            sheet.id: [str(uni_base / r) if not os.path.isabs(r) else r for r in (sheet.reference_images or [])]
            for sheet in sheets
        }
        loc_refs: dict[str, list[str]] = {}
        loc_sheets: dict[str, Any] = {}
        try:
            for loc_id in reg.list_locations(p.universe_id):
                loc = reg.load_location(p.universe_id, loc_id)
                loc_sheets[loc_id] = loc
                loc_refs[loc_id] = [
                    str(uni_base / r) if not os.path.isabs(r) else r for r in (loc.reference_images or [])
                ]
        except Exception:
            loc_refs = {}
        ledger_path = os.path.join(out_dir, "scene_state_ledger.json")
        state_ledger: list[dict[str, Any]] = []
        if os.path.isfile(ledger_path):
            try:
                with open(ledger_path, encoding="utf-8") as f:
                    state_ledger = json.load(f)
            except Exception:
                state_ledger = []
        char_sheets = {sheet.id: sheet for sheet in sheets}
        try:
            final_path = compose_movie_mp4(
                beat_sheet=beat_sheet,
                video_config=video_cfg,
                output_dir=out_dir,
                temp_root=temp_root,
                universe_id=p.universe_id,
                series_id=p.series_id,
                movie_run_id=p.run_id,
                shot_list=shot_list,
                outfits=p.outfits,
                style_prefix=bible.style_prefix,
                include_music=bool(p.config.get("include_music", False)),
                visual_backend=visual_backend,
                character_refs=char_refs,
                location_refs=loc_refs,
                character_sheets=char_sheets,
                assembly_mode=str(manifest.get("assembly_mode") or "rolling_movie"),
                default_music_path=bible.default_music_path,
                render_mode=render_mode,
                spend_ledger=spend_ledger,
                report_out=report_out,
                look_bible=bible.visual_look,
                scene_state_ledger=state_ledger,
                location_sheets=loc_sheets,
            )
        except I2VRejectedError as exc:
            logger.error("Render paused loudly (I2V rejected): %s", exc)
            manifest["blocked_reason"] = "i2v_rejected"
            manifest["i2v_error"] = str(exc)
            manifest["spend_summary"] = spend_ledger.summary()
            with open(os.path.join(out_dir, "manifest.json"), "w", encoding="utf-8") as f:
                json.dump(manifest, f, indent=2)
            return

        if report_out.get("lipsync_report") is not None:
            manifest["lipsync_report"] = report_out["lipsync_report"]
            manifest["voice_timbre_warning"] = any(
                bool(item.get("voice_timbre_warning")) for item in report_out["lipsync_report"]
            )
            manifest["lipsync_pending_count"] = sum(
                1 for item in report_out["lipsync_report"] if item.get("status") == "lipsync_pending"
            )
        manifest["spend_summary"] = report_out.get("spend_summary") or spend_ledger.summary()
        duration = float(p.config.get("duration_budget_sec", 180))
        budget = compute_budget(duration, p.config)
        master = run_master_qc(budget=budget, final_video_path=final_path)
        qc_report["master"] = master
        with open(os.path.join(out_dir, "qc_report.json"), "w", encoding="utf-8") as f:
            json.dump(qc_report, f, indent=2)
        if master.get("status") == "fail":
            repair_budget = RepairBudget()
            master_repairs = [
                attempt_shot_repair(shot_index=0, issue=issue, budget=repair_budget)
                for issue in master.get("issues") or []
            ]
            qc_report["master_repairs"] = master_repairs
            with open(os.path.join(out_dir, "qc_report.json"), "w", encoding="utf-8") as f:
                json.dump(qc_report, f, indent=2)

        manifest["final_video"] = final_path
        manifest.pop("blocked_reason", None)
        if not p.dry_run and not p.review_only:
            manifest["release_state"] = "completed"
            try:
                record_completed_episode(
                    p.universe_id,
                    p.run_id,
                    beat_sheet,
                    series_id=p.series_id,
                    registry=reg,
                )
            except Exception as exc:
                logger.warning("Episode log append skipped for %s/%s: %s", p.universe_id, p.run_id, exc)
        _atomic_write_json(os.path.join(out_dir, "manifest.json"), manifest)
        production_manifest = build_production_manifest(
            run_id=p.run_id,
            universe_id=p.universe_id,
            out_dir=out_dir,
            beat_sheet=beat_sheet,
            shot_list=shot_list,
            continuity=continuity,
            qc_report=qc_report,
            final_video=final_path,
        )
        with open(os.path.join(out_dir, "production_manifest.json"), "w", encoding="utf-8") as f:
            json.dump(production_manifest, f, indent=2)
        save_checkpoint(
            PipelineCheckpoint(
                pipeline_type="movie",
                topic=p.premise[:200],
                channel=p.channel,
                universe_id=p.universe_id,
                movie_run_id=p.run_id,
                beat_sheet_path=os.path.join(out_dir, "beat_sheet.json"),
                shot_list_path=os.path.join(out_dir, "shot_list.json"),
                approvals_path=os.path.join(out_dir, "approvals.json"),
                current_stage="cut",
                completed_stages=["planning", "render"],
            )
        )