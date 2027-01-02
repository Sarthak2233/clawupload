from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Literal


class RunStatus(str, Enum):
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class GenerationKind(str, Enum):
    SCRIPT = "script"
    IMAGE = "image"
    VIDEO_CLIP = "video_clip"


class MediaType(str, Enum):
    IMAGE = "image"
    VIDEO = "video"
    AUDIO = "audio"


PublishScope = Literal["channel_scoped", "niche_scoped", "generic_broll"]
OriginVertical = Literal["publish", "cinema"]


@dataclass
class PublishRun:
    id: str
    pipeline: Literal["shorts", "long"]
    profile: str
    topic: str
    aspect_ratio: str
    channel: str | None = None
    niche: str | None = None
    status: RunStatus = RunStatus.RUNNING
    youtube_video_id: str | None = None
    started_at: str = ""
    completed_at: str | None = None


@dataclass
class MediaBlob:
    id: str
    sha256: str
    file_path: str
    media_type: MediaType
    byte_size: int = 0
    duration_sec: float | None = None
    width: int | None = None
    height: int | None = None
    integrity_status: str = "ok"
    created_at: str = ""


@dataclass
class PublishGeneration:
    id: str
    run_id: str
    kind: GenerationKind
    canonical_hash: str
    source: str
    created_at: str = ""
    scene_index: int | None = None
    reused_from_generation_id: str | None = None
    scope: PublishScope = "channel_scoped"
    channel: str | None = None
    niche: str | None = None
    mood: str | None = None
    tags_json: str | None = None
    prompt_normalized: str | None = None
    payload_json: str | None = None
    model_id: str | None = None
    blob_id: str | None = None
    blob_path: str | None = None


@dataclass
class PublishReuseQuery:
    canonical_hash: str
    aspect_ratio: str
    pipeline: Literal["shorts", "long"]
    profile: str
    channel: str | None = None
    niche: str | None = None
    kind: GenerationKind = GenerationKind.IMAGE
    allow_reframe: bool = False
    allow_cross_channel: bool = False
    prompt_normalized: str | None = None
    similarity_min_score: float = 0.45


@dataclass
class CatalogPublishConfig:
    reuse_ratio: float = 0.0
    max_reuses_per_asset_per_channel: int = 100
    max_reuses_per_asset_global: int = 80
    enabled: bool = True
    cross_channel_reuse: bool = True
    similarity_enabled: bool = True
    similarity_min_score: float = 0.45
    similarity_max_candidates: int = 80


@dataclass
class CatalogTableCounts:
    publish_runs: int = 0
    publish_generations: int = 0
    media_blobs: int = 0
    cinema_universes: int = 0
    cinema_runs: int = 0
    cinema_generations: int = 0


@dataclass
class CinemaUniverse:
    id: str
    display_name: str
    root_path: str
    default_aspect_ratio: str
    yaml_revision: str | None = None
    created_at: str = ""
    updated_at: str = ""


@dataclass
class CinemaSeries:
    id: str
    universe_id: str
    display_name: str
    config_path: str
    created_at: str = ""


@dataclass
class CinemaRun:
    id: str
    universe_id: str
    profile: str
    premise: str
    aspect_ratio: str
    duration_budget_sec: float
    channel: str
    status: RunStatus = RunStatus.RUNNING
    series_id: str | None = None
    youtube_video_id: str | None = None
    started_at: str = ""
    completed_at: str | None = None


@dataclass
class CinemaGeneration:
    id: str
    run_id: str
    universe_id: str
    kind: str
    source: str
    created_at: str = ""
    scene_index: int | None = None
    shot_index: int | None = None
    canonical_hash: str | None = None
    reused_from_generation_id: str | None = None
    reused_blob_id: str | None = None
    character_id: str | None = None
    outfit_preset: str | None = None
    payload_json: str | None = None


@dataclass
class VerticalBlobBridgeAudit:
    """Audit when one vertical consumes a blob first indexed by another (legacy bridge; dormant under cinema_only)."""
    id: str
    blob_id: str
    source_vertical: str
    source_generation_id: str
    consumer_vertical: str
    consumer_run_id: str
    consumer_generation_id: str
    usage_role: str
    policy_flag: str | None = None
    created_at: str = ""


CinemaReuseUsageRole = Literal["new_gen", "flashback", "establishing"]
CinemaReuseMode = Literal["cinema_only"]


@dataclass
class CinemaReuseQuery:
    universe_id: str
    aspect_ratio: str
    profile: str
    kind: str = "image"
    series_id: str | None = None
    character_id: str | None = None
    outfit_preset: str | None = None
    canonical_hash: str | None = None
    source_generation_id: str | None = None
    source_run_id: str | None = None
    shot_index: int | None = None
    usage_role: CinemaReuseUsageRole = "new_gen"


@dataclass
class CatalogCinemaConfig:
    enabled: bool = True
    mode: CinemaReuseMode = "cinema_only"
    allow_reuse_within_universe: bool = True
    require_character_match: bool = True
    require_outfit_match: bool = True