from __future__ import annotations

import os
import threading
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

app = FastAPI(title="ClawUpload Control API", version="0.2.0")

_REPO_ROOT = Path(__file__).resolve().parents[2]
_CLIENT_DIST = _REPO_ROOT / "client" / "dist"


def require_bearer(request: Request) -> None:
    token = os.getenv("CONTROL_API_BEARER_TOKEN", "").strip()
    if not token:
        return
    auth = request.headers.get("Authorization", "")
    if auth != f"Bearer {token}":
        raise HTTPException(status_code=401, detail="invalid or missing bearer token")


class MovieRunRequest(BaseModel):
    universe: str
    premise: str
    channel: str
    characters: list[str]
    outfits: dict[str, str]
    profile: str = Field(..., pattern="^movie_16x9|movie_9x16$")
    duration: int = Field(..., gt=0)
    series: str | None = None
    review_only: bool = False
    async_run: bool = False


class ShortsRunRequest(BaseModel):
    channel: str
    topic: str | None = None
    from_file: bool = True


class ApproveRequest(BaseModel):
    stage: str = Field(..., pattern="^(Story|CanonRefs|Board|Picture)$")
    note: str = ""
    rejected: bool = False


@app.get("/v1/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/v1/status", dependencies=[Depends(require_bearer)])
def studio_status() -> dict[str, Any]:
    from services.control_plane.studio_status import build_studio_status

    return build_studio_status()


@app.get("/v1/studio/capabilities", dependencies=[Depends(require_bearer)])
def studio_capabilities() -> dict[str, Any]:
    from services.control_plane.studio_status import build_studio_status
    from services.production_harness.capability_resolver import CapabilityResolver

    voice = build_studio_status().get("infra", {})
    return CapabilityResolver().to_api_payload(
        voice={
            "xtts_online": voice.get("xtts_online"),
            "effective_voice_provider": voice.get("effective_voice_provider"),
        }
    )


@app.get("/v1/publish/catalog/stats", dependencies=[Depends(require_bearer)])
def publish_catalog_stats() -> dict[str, int]:
    from services.studio_catalog.api import get_studio_catalog

    c = get_studio_catalog().table_counts()
    return {
        "publish_runs": c.publish_runs,
        "generations": c.publish_generations,
        "blobs": c.media_blobs,
    }


@app.get("/v1/cinema/catalog/stats", dependencies=[Depends(require_bearer)])
def cinema_catalog_stats() -> dict[str, int]:
    from services.studio_catalog.api import get_studio_catalog

    c = get_studio_catalog().table_counts()
    return {
        "cinema_universes": c.cinema_universes,
        "cinema_runs": c.cinema_runs,
        "cinema_generations": c.cinema_generations,
    }


@app.get("/v1/cinema/universes", dependencies=[Depends(require_bearer)])
def list_universes() -> dict[str, Any]:
    from services.universe.registry import UniverseRegistry

    return {"universes": UniverseRegistry().list_universes()}


@app.get("/v1/topics", dependencies=[Depends(require_bearer)])
def list_topics(channel: str) -> dict[str, Any]:
    from services.content.topic_store import canonicalize_channel

    ch = canonicalize_channel(channel)
    path = Path("topics") / f"shorts_{ch}.txt"
    pending: list[str] = []
    if path.is_file():
        pending = [ln.strip() for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    return {"channel": ch, "pending": pending, "processed": [], "exhausted": len(pending) == 0}


@app.post("/v1/runs", dependencies=[Depends(require_bearer)])
def start_run(body: ShortsRunRequest) -> dict[str, Any]:
    from services.control_plane.run_registry import create_run, run_to_dict, update_run

    rec = create_run("shorts")

    def _work() -> None:
        try:
            update_run(rec.run_id, status="running", stage="shorts")
            from core.config import get_shorts_idea_pipeline_config
            from pipelines.shorts_pipeline import ShortsPipeline

            cfg = get_shorts_idea_pipeline_config()
            ShortsPipeline(
                config=cfg,
                target_channel=body.channel,
                topic_override=body.topic,
                from_file=body.from_file and not body.topic,
            ).run()
            update_run(rec.run_id, status="completed", stage="done")
        except Exception as exc:
            update_run(rec.run_id, status="failed", error=str(exc))

    threading.Thread(target=_work, daemon=True).start()
    return run_to_dict(rec)


@app.get("/v1/runs/{run_id}", dependencies=[Depends(require_bearer)])
def get_run_status(run_id: str) -> dict[str, Any]:
    from services.control_plane.run_registry import get_run, run_to_dict

    rec = get_run(run_id)
    if not rec:
        raise HTTPException(404, "run not found")
    return run_to_dict(rec)


def _movie_run_dir(universe_id: str, run_id: str) -> Path:
    return Path("output") / "movies" / universe_id / run_id


@app.post("/v1/movie/runs", dependencies=[Depends(require_bearer)])
def create_movie_run(body: MovieRunRequest) -> dict[str, Any]:
    from core.config import get_movie_pipeline_config
    from pipelines.movie_pipeline import MoviePipeline
    from services.production_harness.capability_resolver import CapabilityResolver

    caps = CapabilityResolver().resolve()
    if not body.review_only and not caps.can_start_render and caps.blocked_reason:
        raise HTTPException(
            422,
            detail={"blocked_reason": caps.blocked_reason, "warnings": caps.warnings},
        )
    if not body.characters:
        raise HTTPException(400, "characters required")
    if set(body.outfits.keys()) != set(body.characters):
        raise HTTPException(400, "outfits must cover every character")

    cfg = get_movie_pipeline_config(body.profile)
    cfg["duration_budget_sec"] = float(body.duration)
    cfg["profile_id"] = body.profile

    pipeline = MoviePipeline(
        cfg,
        universe_id=body.universe,
        premise=body.premise,
        channel=body.channel,
        characters=body.characters,
        outfits=body.outfits,
        series_id=body.series,
        review_only=body.review_only,
        profile=body.profile,
    )

    if body.async_run:
        run_id_holder: dict[str, str] = {}

        def _work() -> None:
            pipeline.run()
            run_id_holder["id"] = pipeline.run_id

        t = threading.Thread(target=_work, daemon=True)
        t.start()
        t.join(timeout=0.1)
        return {"run_id": pipeline.run_id, "status": "started", "async": True}

    pipeline.run()
    run_dir = _movie_run_dir(body.universe, pipeline.run_id)
    blocked = None
    manifest_path = run_dir / "manifest.json"
    if manifest_path.is_file():
        import json

        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        blocked = manifest.get("blocked_reason")
    status = "blocked_at_approval" if blocked else ("review_only" if body.review_only else "rendered")
    return {"run_id": pipeline.run_id, "status": status, "blocked_reason": blocked}


@app.post("/v1/movie/runs/{universe_id}/{run_id}/approve", dependencies=[Depends(require_bearer)])
def approve_movie_stage(universe_id: str, run_id: str, body: ApproveRequest) -> dict[str, Any]:
    run_dir = _movie_run_dir(universe_id, run_id)
    if not run_dir.is_dir():
        raise HTTPException(404, "run not found")
    from services.production_harness.approvals import approve_stage

    data = approve_stage(str(run_dir), body.stage, note=body.note, rejected=body.rejected, by="api")
    return {"approvals": data}


if _CLIENT_DIST.is_dir():
    app.mount("/app", StaticFiles(directory=str(_CLIENT_DIST), html=True), name="client")


@app.get("/")
def client_root() -> FileResponse:
    index = _CLIENT_DIST / "index.html"
    if index.is_file():
        return FileResponse(index)
    raise HTTPException(404, "client not built; run npm run build in client/")


def main() -> None:
    import uvicorn

    port = int(os.getenv("CONTROL_API_PORT", "8080"))
    uvicorn.run("control_api.main:app", host="0.0.0.0", port=port, reload=False)


if __name__ == "__main__":
    main()