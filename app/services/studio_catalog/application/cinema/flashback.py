from __future__ import annotations

import os
import shutil
import uuid
from datetime import datetime, timezone

from core.logger import get_logger
from services.studio_catalog.application.blobs import verify_blob
from services.studio_catalog.domain.models import VerticalBlobBridgeAudit
from services.studio_catalog.ports import StudioCatalogPort

logger = get_logger(__name__)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class CinemaReuseService:
    """Legacy bridge: publish blob into cinema run (records vertical_blob_bridge_audit). Dormant under cinema_only."""

    def __init__(self, catalog: StudioCatalogPort):
        self._catalog = catalog

    def try_flashback_blob(
        self,
        *,
        publish_generation_id: str,
        consumer_run_id: str,
        consumer_generation_id: str,
        dest_path: str,
        allow_cross_pipeline_broll: bool,
        usage_role: str = "flashback",
        policy_flag: str | None = None,
    ) -> bool:
        if not allow_cross_pipeline_broll:
            return False
        hit = self._catalog.publish_generations.get_generation(publish_generation_id)
        if not hit or not hit.blob_id:
            return False
        blob = self._catalog.blobs.get_blob(hit.blob_id)
        if not blob or not verify_blob(blob.file_path, blob.sha256):
            if blob and hit.blob_id:
                self._catalog.blobs.set_integrity_status(hit.blob_id, "stale")
            return False

        os.makedirs(os.path.dirname(dest_path) or ".", exist_ok=True)
        shutil.copy2(blob.file_path, dest_path)

        self._catalog.vertical_blob_bridge.record_use(
            VerticalBlobBridgeAudit(
                id=str(uuid.uuid4()),
                blob_id=blob.id,
                source_vertical="publish",
                source_generation_id=hit.id,
                consumer_vertical="cinema",
                consumer_run_id=consumer_run_id,
                consumer_generation_id=consumer_generation_id,
                usage_role=usage_role,
                policy_flag=policy_flag,
                created_at=_now(),
            )
        )
        logger.info(
            "Cross-vertical %s blob %s for cinema run %s",
            usage_role,
            blob.sha256[:12],
            consumer_run_id,
        )
        return True