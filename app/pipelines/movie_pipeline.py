from __future__ import annotations

import json
import os
import uuid
from datetime import datetime, timezone

from core.logger import get_logger
from pipelines.base_pipeline import BasePipeline
from services.cinema.assembly_mode import assembly_mode_for_voice_plan
from services.cinema.continuity_supervisor import audit_continuity
from services.cinema.duration_budgeter import compute_budget
from services.cinema.llm_orchestrator import build_beat_sheet
from services.cinema.movie_assembler import compose_movie_mp4
from services.cinema.shot_planner import build_shot_list
from utils.checkpoint import PipelineCheckpoint, save_checkpoint
from services.studio_catalog.api import (
    cinema_catalog_enabled,
    cinema_catalog_session,
    get_studio_catalog,
)
from services.universe.registry import UniverseRegistry
from services.universe.voice_fallback_resolver import resolve_voice_plan

logger = get_logger(__name__)


class MoviePipeline(BasePipeline):
    def __init__(
        self,
        config: dict,
        *,
        universe_id: str,
        premise: str,
        channel: str,
        characters: list[str],
        outfits: dict[str, str],
        series_id: str | None = None,
        review_only: bool = False,
        dry_run: bool = False,
        profile: str | None = None,
    ):
        super().__init__(config)
        self.universe_id = universe_id
        self.premise = premise
        self.channel = channel
        self.characters = characters
        self.outfits = outfits
        self.series_id = series_id
        self.review_only = review_only
        self.dry_run = dry_run
        self.profile = profile or config.get("profile_id", "movie_16x9")
        self.run_id = str(uuid.uuid4())

    def run(self) -> None:
        reg = UniverseRegistry()
        bible = reg.load_bible(self.universe_id)
        reg.sync_to_catalog(self.universe_id)
        sheets = [reg.load_character(self.universe_id, c) for c in self.characters]

        xtts_url = self.config.get("xtts_service_url") or os.getenv(
            "XTTS_SERVICE_URL", "http://localhost:8020"
        )
        voice_plan = resolve_voice_plan(sheets, xtts_url)
        assembly = assembly_mode_for_voice_plan(voice_plan.mode)

        duration = float(self.config.get("duration_budget_sec", 180))
        budget = compute_budget(duration, self.config)
        aspect = self.config.get("aspect_ratio") or bible.default_aspect_ratio

        out_dir = os.path.join("output", "movies", self.universe_id, self.run_id)
        os.makedirs(out_dir, exist_ok=True)

        beat_sheet = build_beat_sheet(
            premise=self.premise,
            budget=budget,
            universe_id=self.universe_id,
            characters=self.characters,
            outfits=self.outfits,
            bible=bible,
            series_id=self.series_id,
        )
        shot_list = build_shot_list(budget, beat_sheet)
        continuity = audit_continuity(
            beat_sheet=beat_sheet,
            shot_list=shot_list,
            outfits=self.outfits,
        )

        manifest = {
            "run_id": self.run_id,
            "universe_id": self.universe_id,
            "channel": self.channel,
            "profile": self.profile,
            "aspect_ratio": aspect,
            "voice_mode": voice_plan.mode,
            "fallback_reason": voice_plan.fallback_reason,
            "assembly_mode": assembly,
            "continuity_status": continuity["status"],
            "created_at": datetime.now(timezone.utc).isoformat(),
        }

        with open(os.path.join(out_dir, "beat_sheet.json"), "w", encoding="utf-8") as f:
            json.dump(beat_sheet, f, indent=2)
        with open(os.path.join(out_dir, "shot_list.json"), "w", encoding="utf-8") as f:
            json.dump(shot_list, f, indent=2)
        with open(os.path.join(out_dir, "continuity_report.json"), "w", encoding="utf-8") as f:
            json.dump(continuity, f, indent=2)
        with open(os.path.join(out_dir, "manifest.json"), "w", encoding="utf-8") as f:
            json.dump(manifest, f, indent=2)

        with cinema_catalog_session(
            universe_id=self.universe_id,
            profile=self.profile,
            premise=self.premise,
            aspect_ratio=aspect,
            duration_budget_sec=duration,
            channel=self.channel,
            series_id=self.series_id,
            run_id=self.run_id,
        ):
            if cinema_catalog_enabled():
                catalog = get_studio_catalog()
                catalog.cinema_generations.add_planning_artifact(
                    run_id=self.run_id,
                    universe_id=self.universe_id,
                    kind="beat_sheet",
                    payload=beat_sheet,
                )
                catalog.cinema_generations.add_planning_artifact(
                    run_id=self.run_id,
                    universe_id=self.universe_id,
                    kind="shot_list",
                    payload=shot_list,
                )
                catalog.cinema_generations.add_planning_artifact(
                    run_id=self.run_id,
                    universe_id=self.universe_id,
                    kind="continuity_report",
                    payload=continuity,
                )

        logger.info(
            "Movie run %s universe=%s assembly=%s voice=%s continuity=%s",
            self.run_id,
            self.universe_id,
            assembly,
            voice_plan.mode,
            continuity["status"],
        )

        save_checkpoint(
            PipelineCheckpoint(
                pipeline_type="movie",
                topic=self.premise[:200],
                channel=self.channel,
                universe_id=self.universe_id,
                movie_run_id=self.run_id,
                beat_sheet_path=os.path.join(out_dir, "beat_sheet.json"),
                shot_list_path=os.path.join(out_dir, "shot_list.json"),
                completed_stages=["planning"],
            )
        )

        if self.review_only or self.dry_run:
            logger.info("Stopping after planning (review_only=%s)", self.review_only)
            return

        if continuity["status"] != "pass":
            logger.error("Continuity failed; aborting render")
            return

        temp_root = os.path.join("temp", "movies", self.run_id)
        video_cfg = dict(self.config)
        video_cfg.setdefault("aspect_ratio", aspect)
        final_path = compose_movie_mp4(
            beat_sheet=beat_sheet,
            video_config=video_cfg,
            output_dir=out_dir,
            temp_root=temp_root,
            universe_id=self.universe_id,
            series_id=self.series_id,
            movie_run_id=self.run_id,
            shot_list=shot_list,
            outfits=self.outfits,
            style_prefix=bible.style_prefix,
            include_music=bool(self.config.get("include_music", False)),
        )
        manifest["final_video"] = final_path
        with open(os.path.join(out_dir, "manifest.json"), "w", encoding="utf-8") as f:
            json.dump(manifest, f, indent=2)