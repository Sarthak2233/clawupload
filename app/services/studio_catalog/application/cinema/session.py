from __future__ import annotations

import os
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Iterator

from core.logger import get_logger
from services.studio_catalog.catalog import get_studio_catalog
from services.studio_catalog.domain.models import CinemaRun, RunStatus

logger = get_logger(__name__)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def cinema_catalog_enabled() -> bool:
    return os.getenv("CLAWUPLOAD_NO_CATALOG", "").lower() not in ("1", "true", "yes")


@contextmanager
def cinema_catalog_session(
    *,
    universe_id: str,
    profile: str,
    premise: str,
    aspect_ratio: str,
    duration_budget_sec: float,
    channel: str,
    series_id: str | None = None,
    run_id: str | None = None,
) -> Iterator[str]:
    """Create cinema_runs row; callers record cinema_generations via catalog port."""
    if not cinema_catalog_enabled():
        rid = run_id or str(uuid.uuid4())
        yield rid
        return

    catalog = get_studio_catalog()
    rid = run_id or str(uuid.uuid4())
    run = CinemaRun(
        id=rid,
        universe_id=universe_id,
        series_id=series_id,
        profile=profile,
        premise=premise,
        aspect_ratio=aspect_ratio,
        duration_budget_sec=duration_budget_sec,
        channel=channel,
        status=RunStatus.RUNNING,
        started_at=_now(),
    )
    catalog.cinema_runs.create_run(run)
    logger.info("Studio catalog cinema run started: %s", rid)
    try:
        yield rid
        run.status = RunStatus.COMPLETED
        run.completed_at = _now()
        catalog.cinema_runs.update_run(run)
    except Exception:
        run.status = RunStatus.FAILED
        run.completed_at = _now()
        catalog.cinema_runs.update_run(run)
        raise