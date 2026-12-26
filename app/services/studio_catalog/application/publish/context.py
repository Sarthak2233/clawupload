from __future__ import annotations

from contextvars import ContextVar
from dataclasses import dataclass


@dataclass
class PublishCatalogContext:
    run_id: str
    pipeline: str
    profile: str
    aspect_ratio: str
    channel: str | None = None
    niche: str | None = None
    catalog_enabled: bool = True
    force_regen: bool = False
    allow_reframe: bool = False


_ctx: ContextVar[PublishCatalogContext | None] = ContextVar("publish_catalog_ctx", default=None)


def get_publish_catalog_context() -> PublishCatalogContext | None:
    return _ctx.get()


def set_publish_catalog_context(ctx: PublishCatalogContext | None):
    return _ctx.set(ctx)


def reset_publish_catalog_context(token) -> None:
    _ctx.reset(token)