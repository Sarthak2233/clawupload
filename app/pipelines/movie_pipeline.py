from __future__ import annotations

import uuid

from core.logger import get_logger
from pipelines.base_pipeline import BasePipeline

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
        run_id: str | None = None,
        plot_prompt: str | None = None,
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
        self.run_id = run_id or str(uuid.uuid4())
        self.plot_prompt = plot_prompt

    def run(self, *, resume: bool = False) -> None:
        from services.production_harness.director import ProductionDirector

        ProductionDirector(self).execute(resume=resume)