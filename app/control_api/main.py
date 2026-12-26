from __future__ import annotations

import os
from typing import Any

from fastapi import Depends, FastAPI, HTTPException, Request
from pydantic import BaseModel, Field

app = FastAPI(title="ClawUpload Control API", version="0.1.0")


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


@app.get("/v1/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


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


@app.post("/v1/movie/runs", dependencies=[Depends(require_bearer)])
def create_movie_run(body: MovieRunRequest) -> dict[str, str]:
    from core.config import get_movie_pipeline_config
    from pipelines.movie_pipeline import MoviePipeline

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
    pipeline.run()
    status = "review_only" if body.review_only else "rendered"
    return {"run_id": pipeline.run_id, "status": status}


def main() -> None:
    import uvicorn

    port = int(os.getenv("CONTROL_API_PORT", "8080"))
    uvicorn.run("control_api.main:app", host="0.0.0.0", port=port, reload=False)


if __name__ == "__main__":
    main()