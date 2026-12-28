import json
import os
from dataclasses import asdict, dataclass, field
from core.logger import get_logger

logger = get_logger(__name__)

CHECKPOINT_FILE = os.path.join("temp", "run_state.json")


def _checkpoint_path() -> str:
    scope = os.getenv("CLAWUPLOAD_CHANNEL_SCOPE", "").strip().upper()
    if scope and scope.replace("_", "").isalnum():
        return os.path.join("temp", "channels", scope, "run_state.json")
    return CHECKPOINT_FILE


@dataclass
class PipelineCheckpoint:
    """Stores the execution state of an active or interrupted pipeline run."""
    pipeline_type: str = ""  # shorts, long, or movie
    topic: str = ""
    universe_id: str = ""
    movie_run_id: str = ""
    beat_sheet_path: str = ""
    shot_list_path: str = ""
    channel: str = ""
    domain: str = ""  # legacy alias; prefer channel
    topic_hash: str = ""
    article_id: str = ""
    article_ids: list[str] = field(default_factory=list)
    script: str = ""
    image_dir: str = ""
    video_path: str = ""
    video_id: str = ""
    completed_stages: list[str] = field(default_factory=list)
    current_stage: str = ""
    approvals_path: str = ""
    max_duration_seconds: float = 180.0

    def mark_stage(self, stage: str):
        if stage not in self.completed_stages:
            self.completed_stages.append(stage)

    def has_stage(self, stage: str) -> bool:
        return stage in self.completed_stages


def save_checkpoint(cp: PipelineCheckpoint) -> None:
    """Save current pipeline checkpoint (scoped per channel when CLAWUPLOAD_CHANNEL_SCOPE is set)."""
    target = _checkpoint_path()
    os.makedirs(os.path.dirname(target) or "temp", exist_ok=True)
    try:
        with open(target, "w", encoding="utf-8") as f:
            json.dump(asdict(cp), f, indent=2)
        logger.info("Saved pipeline checkpoint (stages: %s)", cp.completed_stages)
    except Exception as exc:
        logger.warning("Failed to save pipeline checkpoint: %s", exc)


def load_checkpoint(pipeline_type: str = "") -> PipelineCheckpoint | None:
    """Load existing pipeline checkpoint if available."""
    target = _checkpoint_path()
    if not os.path.exists(target):
        return None
    try:
        with open(target, "r", encoding="utf-8") as f:
            data = json.load(f)
        from dataclasses import fields as dc_fields
        known = {f.name for f in dc_fields(PipelineCheckpoint)}
        filtered = {k: v for k, v in data.items() if k in known}
        cp = PipelineCheckpoint(**filtered)
        if pipeline_type and cp.pipeline_type != pipeline_type:
            logger.info("Ignoring checkpoint for different pipeline_type (%s vs %s)", cp.pipeline_type, pipeline_type)
            return None
        logger.info("Loaded active pipeline checkpoint for '%s' (stages: %s)", cp.topic[:30], cp.completed_stages)
        return cp
    except Exception as exc:
        logger.warning("Failed to load pipeline checkpoint: %s", exc)
        return None


def clear_checkpoint() -> None:
    """Remove checkpoint file upon successful pipeline completion."""
    target = _checkpoint_path()
    if os.path.exists(target):
        try:
            os.remove(target)
            logger.info("Cleared pipeline checkpoint")
        except Exception as exc:
            logger.warning("Failed to clear checkpoint: %s", exc)
