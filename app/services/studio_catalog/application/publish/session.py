from __future__ import annotations

import os
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Iterator

from core.logger import get_logger
from services.studio_catalog.application.publish.context import (
    PublishCatalogContext,
    reset_publish_catalog_context,
    set_publish_catalog_context,
)
from services.studio_catalog.catalog import get_studio_catalog
from services.studio_catalog.domain.models import PublishRun, RunStatus

logger = get_logger(__name__)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


@contextmanager
def publish_catalog_session(
    *,
    pipeline: str,
    profile: str,
    topic: str,
    aspect_ratio: str,
    channel: str | None = None,
    niche: str | None = None,
) -> Iterator[str]:
    """Create publish_runs row and set context for media generator hooks."""
    no_catalog = os.getenv("CLAWUPLOAD_NO_CATALOG", "").lower() in ("1", "true", "yes")
    force_regen = os.getenv("CLAWUPLOAD_FORCE_REGEN", "").lower() in ("1", "true", "yes")
    allow_reframe = os.getenv("CLAWUPLOAD_ARCHIVE_ALLOW_REFRAME", "").lower() in (
        "1",
        "true",
        "yes",
    )

    catalog = get_studio_catalog()
    run_id = str(uuid.uuid4())
    run = PublishRun(
        id=run_id,
        pipeline=pipeline,  # type: ignore[arg-type]
        profile=profile,
        topic=topic,
        aspect_ratio=aspect_ratio,
        channel=channel,
        niche=niche,
        status=RunStatus.RUNNING,
        started_at=_now(),
    )
    catalog.publish_runs.create_run(run)

    ctx = PublishCatalogContext(
        run_id=run_id,
        pipeline=pipeline,
        profile=profile,
        aspect_ratio=aspect_ratio,
        channel=channel,
        niche=niche,
        catalog_enabled=not no_catalog,
        force_regen=force_regen,
        allow_reframe=allow_reframe,
    )
    token = set_publish_catalog_context(ctx)
    logger.info("Studio catalog publish run started: %s", run_id)
    try:
        yield run_id
        run.status = RunStatus.COMPLETED
        run.completed_at = _now()
        catalog.publish_runs.update_run(run)
    except Exception:
        run.status = RunStatus.FAILED
        run.completed_at = _now()
        catalog.publish_runs.update_run(run)
        raise
    finally:
        reset_publish_catalog_context(token)