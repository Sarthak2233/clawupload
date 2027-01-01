from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import threading
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from services.control_plane.channel_discovery import (
    apply_runtime_credentials,
    channel_oauth_ready,
    discover_channels,
    resolve_active_channel,
)

from services.control_plane.effective_config import (
    CONFIG_ALLOWLIST,
    GLOBAL_CONFIG_KEYS,
    build_effective_config,
)

app = FastAPI(title="ClawUpload Control API", version="0.3.0")

_REPO_ROOT = Path(__file__).resolve().parents[2]
_CLIENT_DIST = _REPO_ROOT / "client" / "dist"

_ACTIVE_CHANNEL_PROCS: dict[str, subprocess.Popen[Any]] = {}
_PROCS_LOCK = threading.Lock()
_MOVIE_RELEASE_LOCK = threading.Lock()


def require_bearer(request: Request) -> None:
    token = os.getenv("CONTROL_API_BEARER_TOKEN", "").strip()
    allow_insecure = os.getenv("CONTROL_API_ALLOW_INSECURE", "").lower() in ("1", "true", "yes")
    if not token:
        if allow_insecure:
            return
        raise HTTPException(status_code=401, detail="CONTROL_API_BEARER_TOKEN is required")
    auth = request.headers.get("Authorization", "")
    if auth != f"Bearer {token}":
        raise HTTPException(status_code=401, detail="invalid or missing bearer token")


class MovieRunRequest(BaseModel):
    universe: str
    premise: str
    channel: str
    characters: list[str]
    outfits: dict[str, str]
    profile: str = Field(..., pattern="^(movie_16x9|movie_9x16|movie_pilot_90s)$")
    duration: int = Field(..., gt=0)
    series: str | None = None
    review_only: bool = False
    async_run: bool = True
    render_mode: str | None = None
    plot_prompt: str | None = None


class ProduceRunRequest(BaseModel):
    pipeline: str = "shorts"
    channel: str
    topic: str | None = None
    prompt_override: str | None = None
    from_file: bool = True
    niche: str | None = None
    num_scenes: int | None = None
    num_images: int | None = None
    include_music: bool | None = None
    music_path: str | None = None
    dry_run: bool | None = None


class ApproveRequest(BaseModel):
    stage: str = Field(..., pattern="^(Story|CanonRefs|Board|Picture)$")
    note: str = ""
    rejected: bool = False


class TopicCreate(BaseModel):
    channel: str
    topic_text: str


class TopicEdit(BaseModel):
    channel: str
    topic_text: str


class ChannelActivate(BaseModel):
    channel: str


class ChannelCreate(BaseModel):
    channel: str


class ChannelEnvPut(BaseModel):
    values: dict[str, str]


class OauthClientUpload(BaseModel):
    client: dict[str, Any]


class YoutubeConnectComplete(BaseModel):
    code: str
    state: str | None = None


class ChannelOpenRouter(BaseModel):
    OPENROUTER_API_KEY: str


class ChannelRunPodBody(BaseModel):
    api_key: str


class ChannelR2Body(BaseModel):
    endpoint: str
    bucket: str
    access_key_id: str
    secret_access_key: str


class RunPodLaunchBody(BaseModel):
    channel: str | None = None
    gpu_key: str | None = None
    spot: bool | None = None
    max_session_usd: float | None = None
    max_session_minutes: int | None = None
    idle_timeout_sec: int | None = None


class ConfigPatch(BaseModel):
    channel: str | None = None
    values: dict[str, Any]


class SchedulerBody(BaseModel):
    enabled: bool


class ChannelSchedulePut(BaseModel):
    channel: str
    enabled: bool = False
    mode: str = "interval"
    interval_minutes: int = 360
    cron: str | None = None
    active_window: dict[str, Any] | None = None
    keep_alive: dict[str, Any] | None = None
    max_runs_per_day: int = 0
    skip_if_paused: bool = True


class PlaylistUpdateBody(BaseModel):
    updates: dict[str, Any]


class SeriesCreate(BaseModel):
    id: str
    display_name: str | None = None
    description: str = ""


class MovieResumeRequest(BaseModel):
    channel: str = "GENERAL"
    characters: list[str]
    outfits: dict[str, str]
    profile: str = "movie_16x9"


class UniverseCreate(BaseModel):
    id: str
    display_name: str | None = None
    default_aspect_ratio: str = "16:9"
    style_prefix: str = ""
    owner_channel: str | None = None
    story_mode: str = "episodic"
    planned_episodes: int | None = None


class UniverseExtendBody(BaseModel):
    channel: str | None = None
    additional: int = Field(1, ge=1, le=50)


class MovieScriptEditBody(BaseModel):
    channel: str | None = None
    title: str | None = None
    premise: str | None = None
    scenes: list[dict[str, Any]] | None = None
    screenplay_md: str | None = None
    shot_notes: dict[str, str] | None = None


class MovieReleaseBody(BaseModel):
    channel: str | None = None
    note: str = ""


class CharacterCreate(BaseModel):
    id: str
    display_name: str | None = None
    traits: str = ""
    outfit_id: str = "default"
    outfit_description: str = "casual look"
    voice_profile: str = ""
    voice_engine: str = "qwen3_tts"
    voice_preset: str | None = None
    channel: str | None = None


class LocationCreate(BaseModel):
    id: str
    display_name: str | None = None
    environment_traits: str = ""
    lighting_default: str = ""


class CastingMessageBody(BaseModel):
    message: str


class CastingLockBody(BaseModel):
    proposal: dict[str, Any]
    generate_assets: bool = False


class CastPolicyBody(BaseModel):
    policy: str = Field(..., pattern="^(confirm_all|auto_minor_only|auto_all)$")


class CharacterLifecycleBody(BaseModel):
    cast_status: str | None = None
    role: str | None = None
    authority: str | None = None
    pinned: bool | None = None
    departed_in: str | None = None


class ModelApprovalBody(BaseModel):
    approved: bool
    note: str = ""


class PlotMandateCreate(BaseModel):
    summary: str
    scope: str = "next_episode"
    episode_ref: str | None = None


class PlotMandateUpdate(BaseModel):
    status: str = Field(..., pattern="^(active|fulfilled|archived)$")


class LongTopicCreate(BaseModel):
    niche: str
    topic_text: str
    channel: str | None = None


class LongTopicCurate(BaseModel):
    niche: str
    count: int = Field(5, ge=1, le=20)
    duration_minutes: int = Field(8, ge=3, le=30)
    channel: str | None = None


_SAFE_ID = re.compile(r"^[A-Za-z][A-Za-z0-9_-]{0,63}$")


def _require_safe_id(value: str, *, kind: str) -> str:
    cleaned = (value or "").strip()
    if cleaned.startswith("_") or not _SAFE_ID.match(cleaned):
        raise HTTPException(400, detail=f"invalid {kind} id")
    return cleaned


def _movie_run_dir(universe_id: str, run_id: str) -> Path:
    return Path("output") / "movies" / universe_id / run_id


def _norm_channel(channel: str | None) -> str | None:
    cleaned = str(channel or "").strip().upper()
    return cleaned or None


def _atomic_write_json(path: Path, payload: Any) -> None:
    import tempfile

    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".api_", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_name, path)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def _assert_universe_owner(universe_id: str, channel: str | None) -> Any:
    from services.universe.registry import UniverseRegistry

    reg = UniverseRegistry()
    try:
        bible = reg.load_bible(universe_id)
    except FileNotFoundError as exc:
        raise HTTPException(404, "universe not found") from exc
    want = _norm_channel(channel)
    if want is not None:
        if bible.owner_channel != want:
            raise HTTPException(403, f"universe '{universe_id}' does not belong to channel {want}")
    return bible


def _resolve_movie_run_channel(universe_id: str, manifest: dict[str, Any]) -> str | None:
    ch = _norm_channel(manifest.get("channel"))
    if ch is not None:
        return ch
    from services.universe.registry import UniverseRegistry

    try:
        return UniverseRegistry().load_bible(universe_id).owner_channel
    except FileNotFoundError:
        return None


def _assert_movie_run_owner(
    universe_id: str,
    run_id: str,
    channel: str | None,
) -> tuple[Path, dict[str, Any]]:
    run_dir = _movie_run_dir(universe_id, run_id)
    if not run_dir.is_dir():
        raise HTTPException(404, "run not found")
    manifest: dict[str, Any] = {}
    mp = run_dir / "manifest.json"
    if mp.is_file():
        try:
            manifest = json.loads(mp.read_text(encoding="utf-8"))
        except Exception:
            manifest = {}
    want = _norm_channel(channel)
    if want is not None:
        owner = _resolve_movie_run_channel(universe_id, manifest)
        if owner != want:
            raise HTTPException(403, f"movie run '{universe_id}/{run_id}' does not belong to channel {want}")
    return run_dir, manifest


def _assert_run_owner(run_id: str, channel: str | None) -> None:
    want = _norm_channel(channel)
    if want is None:
        return
    from services.control_plane.run_registry import get_run
    from services.observability.run_trace import load_run_trace

    rec = get_run(run_id)
    if rec is not None:
        rec_ch = _norm_channel(rec.channel)
        if rec_ch != want:
            raise HTTPException(403, f"run '{run_id}' does not belong to channel {want}")
        return
    trace = load_run_trace(run_id)
    if trace is not None:
        tr_ch = _norm_channel(trace.get("channel"))
        if tr_ch != want:
            raise HTTPException(403, f"run '{run_id}' does not belong to channel {want}")


@app.get("/v1/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/v1/status", dependencies=[Depends(require_bearer)])
def studio_status(channel: str | None = None) -> dict[str, Any]:
    from core.state import state
    from services.control_plane.studio_status import build_studio_status
    from services.storage.channel_credentials import resolve_openrouter_key

    active = (channel or resolve_active_channel() or "").strip().upper() or None
    payload = build_studio_status(active)
    paused = bool(
        state.get_channel_setting(active, "runtime_overrides.pause_all_uploads", payload.get("runtime", {}).get("pause_all_uploads"))
    )
    payload["readiness"] = {
        "openrouter_configured": bool(resolve_openrouter_key(active)),
        "active_channel": active,
        "channel_oauth_ready": channel_oauth_ready(active) if active else False,
        "uploads_paused": paused,
    }
    return payload


@app.get("/v1/voice", dependencies=[Depends(require_bearer)])
def voice_status(channel: str | None = None) -> dict[str, Any]:
    from services.control_plane.effective_config import resolve_effective_voice

    active = (channel or resolve_active_channel() or "").strip().upper() or None
    apply_runtime_credentials(active)
    return resolve_effective_voice(active)


@app.get("/v1/voice/models", dependencies=[Depends(require_bearer)])
def voice_models(channel: str | None = None, refresh: int = 0) -> dict[str, Any]:
    from services.control_plane.effective_config import build_voice_catalog

    active = (channel or resolve_active_channel() or "").strip().upper() or None
    apply_runtime_credentials(active)
    return build_voice_catalog(active, force_refresh=bool(refresh))


@app.get("/v1/pricing/estimate", dependencies=[Depends(require_bearer)])
def pricing_estimate(
    pipeline: str = "shorts",
    channel: str | None = None,
    num_scenes: int | None = None,
    num_images: int | None = None,
    duration_sec: float | None = None,
    render_mode: str = "hybrid",
    resolution: str = "720p",
    prompt_chars: int | None = None,
    retake_multiplier: float = 1.5,
    max_movie_cost_usd: float | None = None,
    refresh: int = 0,
) -> dict[str, Any]:
    from services.control_plane.vertical_cost_estimator import estimate_vertical_cost

    active = (channel or resolve_active_channel() or "").strip().upper() or None
    apply_runtime_credentials(active)
    return estimate_vertical_cost(
        pipeline,
        channel=active,
        num_scenes=num_scenes,
        num_images=num_images,
        duration_sec=duration_sec,
        render_mode=render_mode,
        resolution=resolution,
        prompt_chars=prompt_chars,
        retake_multiplier=retake_multiplier,
        max_movie_cost_usd=max_movie_cost_usd,
        force_refresh=bool(refresh),
    )


@app.get("/v1/compute-hub/status", dependencies=[Depends(require_bearer)])
def compute_hub_status() -> dict[str, Any]:
    from services.compute_hub.client import ComputeHubClient

    return ComputeHubClient().status_summary()


@app.get("/v1/studio/capabilities", dependencies=[Depends(require_bearer)])
def studio_capabilities(channel: str | None = None) -> dict[str, Any]:
    from services.control_plane.studio_status import build_studio_status
    from services.production_harness.capability_resolver import CapabilityResolver

    active = (channel or resolve_active_channel() or "").strip().upper() or None
    apply_runtime_credentials(active)
    voice = build_studio_status(active).get("infra", {})
    return CapabilityResolver().to_api_payload(
        voice={
            "effective_voice_provider": voice.get("effective_voice_provider"),
            "voice": voice.get("voice"),
        }
    )


@app.get("/v1/publish/catalog/stats", dependencies=[Depends(require_bearer)])
def publish_catalog_stats(channel: str | None = None) -> dict[str, int]:
    from services.studio_catalog.api import get_studio_catalog

    return get_studio_catalog().publish_stats(channel=_norm_channel(channel))


@app.get("/v1/cinema/catalog/stats", dependencies=[Depends(require_bearer)])
def cinema_catalog_stats(channel: str | None = None) -> dict[str, int]:
    from services.studio_catalog.api import get_studio_catalog
    from services.universe.registry import UniverseRegistry

    want = _norm_channel(channel)
    if want is not None:
        uni_ids = UniverseRegistry().list_universes(channel=want)
        return get_studio_catalog().cinema_stats(universe_ids=uni_ids)
    return get_studio_catalog().cinema_stats()


@app.get("/v1/setup", dependencies=[Depends(require_bearer)])
def setup_checklist(channel: str | None = None) -> dict[str, Any]:
    from services.control_plane.setup_status import build_setup_checklist

    apply_runtime_credentials(channel)
    return build_setup_checklist(channel)


@app.get("/v1/config/fields", dependencies=[Depends(require_bearer)])
def config_fields() -> dict[str, Any]:
    from services.control_plane.setup_status import CONFIG_FIELDS

    return {"fields": CONFIG_FIELDS}


@app.get("/v1/cinema/universes", dependencies=[Depends(require_bearer)])
def list_universes(channel: str | None = None) -> dict[str, Any]:
    from services.universe.registry import UniverseRegistry

    return {"universes": UniverseRegistry().list_universes(channel=_norm_channel(channel))}


def _universe_detail(universe_id: str) -> dict[str, Any]:
    from services.universe.registry import UniverseRegistry

    reg = UniverseRegistry()
    try:
        bible = reg.load_bible(universe_id)
    except FileNotFoundError as exc:
        raise HTTPException(404, "universe not found") from exc
    characters = []
    for char_id in reg.list_characters(universe_id):
        sheet = reg.load_character(universe_id, char_id)
        characters.append(
            {
                "id": sheet.id,
                "display_name": sheet.display_name,
                "immutable_traits": sheet.immutable_traits,
                "voice_profile": sheet.voice_profile,
                "voice_engine": sheet.voice_engine,
                "voice_preset": sheet.voice_preset,
                "has_voice_seed": bool(sheet.speaker_wav and os.path.isfile(sheet.speaker_wav)),
                "reference_images": sheet.reference_images,
                "outfits": {k: v.description for k, v in sheet.outfits.items()},
                "role": sheet.role,
                "cast_status": sheet.cast_status,
                "authority": sheet.authority,
                "pinned": sheet.pinned,
                "canon_approval_status": sheet.canon_approval_status,
                "canon_approval_note": sheet.canon_approval_note,
                "introduced_in": sheet.introduced_in,
                "last_seen_in": sheet.last_seen_in,
                "departed_in": sheet.departed_in,
                "personality_notes": sheet.personality_notes,
                "relationships": sheet.relationships,
            }
        )
    locations = []
    for loc_id in reg.list_locations(universe_id):
        loc = reg.load_location(universe_id, loc_id)
        locations.append(
            {
                "id": loc.id,
                "display_name": loc.display_name,
                "environment_traits": loc.environment_traits,
                "lighting_default": loc.lighting_default,
                "reference_images": loc.reference_images,
            }
        )
    mandates = [
        {
            "id": m.id,
            "summary": m.summary,
            "scope": m.scope,
            "status": m.status,
            "authority": m.authority,
            "episode_ref": m.episode_ref,
        }
        for m in reg.list_plot_mandates(universe_id)
    ]
    series = []
    for sid in reg.list_series(universe_id):
        arc = reg.load_series(universe_id, sid)
        series.append(
            {
                "id": arc.id,
                "display_name": arc.display_name,
                "description": arc.tone_shift,
                "inherits_canon": arc.inherits_canon,
            }
        )
    return {
        "id": bible.id,
        "display_name": bible.display_name,
        "default_aspect_ratio": bible.default_aspect_ratio,
        "style_prefix": bible.style_prefix,
        "auto_cast_policy": bible.auto_cast_policy,
        "owner_channel": bible.owner_channel,
        "story_mode": bible.story_mode,
        "planned_episodes": bible.planned_episodes,
        "universe_status": bible.universe_status,
        "episode_count": len(reg.read_episode_log(universe_id)),
        "characters": characters,
        "locations": locations,
        "series": series,
        "plot_mandates": mandates,
    }


@app.get("/v1/cinema/universes/{universe_id}", dependencies=[Depends(require_bearer)])
def show_universe(universe_id: str, channel: str | None = None) -> dict[str, Any]:
    _assert_universe_owner(universe_id, channel)
    return _universe_detail(universe_id)


@app.get("/v1/cinema/universes/{universe_id}/episodes", dependencies=[Depends(require_bearer)])
def list_universe_episodes(universe_id: str, channel: str | None = None) -> dict[str, Any]:
    from dataclasses import asdict

    from services.universe.registry import UniverseRegistry

    universe_id = _require_safe_id(universe_id, kind="universe")
    bible = _assert_universe_owner(universe_id, channel)
    entries = UniverseRegistry().read_episode_log(universe_id)
    return {
        "universe_id": universe_id,
        "story_mode": bible.story_mode,
        "planned_episodes": bible.planned_episodes,
        "universe_status": bible.universe_status,
        "episodes": [asdict(e) for e in entries],
    }


@app.post("/v1/cinema/universes/{universe_id}/extend", dependencies=[Depends(require_bearer)])
def extend_universe_route(universe_id: str, body: UniverseExtendBody) -> dict[str, Any]:
    from services.universe.registry import UniverseRegistry

    universe_id = _require_safe_id(universe_id, kind="universe")
    _assert_universe_owner(universe_id, body.channel)
    UniverseRegistry().extend_planned_episodes(universe_id, additional=body.additional)
    return _universe_detail(universe_id)


@app.post("/v1/cinema/universes", dependencies=[Depends(require_bearer)])
def create_universe(body: UniverseCreate) -> dict[str, Any]:
    from services.universe.registry import UniverseRegistry

    universe_id = _require_safe_id(body.id, kind="universe")
    aspect = body.default_aspect_ratio if body.default_aspect_ratio in ("16:9", "9:16") else "16:9"
    owner = _norm_channel(body.owner_channel or resolve_active_channel())
    reg = UniverseRegistry()
    try:
        reg.init_universe(
            universe_id,
            display_name=body.display_name or universe_id,
            default_aspect_ratio=aspect,
            style_prefix=body.style_prefix or "",
            owner_channel=owner,
            story_mode=body.story_mode,
            planned_episodes=body.planned_episodes,
        )
    except FileExistsError as exc:
        raise HTTPException(409, "universe already exists") from exc
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    reg.sync_to_catalog(universe_id)
    return _universe_detail(universe_id)


@app.post("/v1/cinema/universes/{universe_id}/characters", dependencies=[Depends(require_bearer)])
def create_character(universe_id: str, body: CharacterCreate, channel: str | None = None) -> dict[str, Any]:
    from services.universe.registry import UniverseRegistry

    universe_id = _require_safe_id(universe_id, kind="universe")
    _assert_universe_owner(universe_id, body.channel or channel)
    char_id = _require_safe_id(body.id, kind="character")
    outfit_id = _require_safe_id(body.outfit_id or "default", kind="outfit")
    reg = UniverseRegistry()
    try:
        reg.load_bible(universe_id)
    except FileNotFoundError as exc:
        raise HTTPException(404, "universe not found") from exc
    try:
        reg.add_character(
            universe_id,
            char_id,
            display_name=body.display_name or char_id,
            immutable_traits=body.traits or "",
            outfits={outfit_id: body.outfit_description or "casual look"},
            voice_profile=body.voice_profile or "",
            voice_engine=body.voice_engine or "qwen3_tts",
            voice_preset=body.voice_preset,
        )
    except FileExistsError as exc:
        raise HTTPException(409, "character already exists") from exc
    return _universe_detail(universe_id)


@app.post(
    "/v1/cinema/universes/{universe_id}/series",
    dependencies=[Depends(require_bearer)],
)
def create_series(universe_id: str, body: SeriesCreate) -> dict[str, Any]:
    from services.universe.registry import UniverseRegistry

    universe_id = _require_safe_id(universe_id, kind="universe")
    series_id = _require_safe_id(body.id, kind="series")
    reg = UniverseRegistry()
    try:
        reg.load_bible(universe_id)
    except FileNotFoundError as exc:
        raise HTTPException(404, "universe not found") from exc
    try:
        reg.add_series(
            universe_id,
            series_id,
            display_name=body.display_name or series_id,
            tone_shift=body.description or "",
        )
    except FileExistsError as exc:
        raise HTTPException(409, "series already exists") from exc
    return {"universe_id": universe_id, "series_id": series_id}


@app.post(
    "/v1/cinema/universes/{universe_id}/characters/{char_id}/portrait",
    dependencies=[Depends(require_bearer)],
)
def create_character_portrait(universe_id: str, char_id: str) -> dict[str, Any]:
    from services.universe.portrait import generate_character_portrait

    apply_runtime_credentials(resolve_active_channel())
    universe_id = _require_safe_id(universe_id, kind="universe")
    char_id = _require_safe_id(char_id, kind="character")
    try:
        rel = generate_character_portrait(universe_id, char_id)
    except FileNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    return {"universe_id": universe_id, "character_id": char_id, "reference_image": rel}


@app.post(
    "/v1/cinema/universes/{universe_id}/characters/{char_id}/canon-pack",
    dependencies=[Depends(require_bearer)],
)
def create_character_canon_pack(universe_id: str, char_id: str) -> dict[str, Any]:
    from services.universe.portrait import generate_character_canon_pack

    apply_runtime_credentials(resolve_active_channel())
    universe_id = _require_safe_id(universe_id, kind="universe")
    char_id = _require_safe_id(char_id, kind="character")
    try:
        rels = generate_character_canon_pack(universe_id, char_id)
    except FileNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    return {"universe_id": universe_id, "character_id": char_id, "reference_images": rels}


@app.post(
    "/v1/cinema/universes/{universe_id}/characters/{char_id}/voice-seed",
    dependencies=[Depends(require_bearer)],
)
def create_character_voice_seed(universe_id: str, char_id: str) -> dict[str, Any]:
    from services.universe.voice_seed import generate_voice_seed

    apply_runtime_credentials(resolve_active_channel())
    universe_id = _require_safe_id(universe_id, kind="universe")
    char_id = _require_safe_id(char_id, kind="character")
    try:
        rel = generate_voice_seed(universe_id, char_id)
    except FileNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(503, str(exc)) from exc
    return {"universe_id": universe_id, "character_id": char_id, "voice_seed": rel}


@app.post(
    "/v1/cinema/universes/{universe_id}/locations",
    dependencies=[Depends(require_bearer)],
)
def create_location(universe_id: str, body: LocationCreate) -> dict[str, Any]:
    from services.universe.registry import UniverseRegistry

    universe_id = _require_safe_id(universe_id, kind="universe")
    loc_id = _require_safe_id(body.id, kind="location")
    reg = UniverseRegistry()
    try:
        reg.load_bible(universe_id)
    except FileNotFoundError as exc:
        raise HTTPException(404, "universe not found") from exc
    try:
        reg.add_location(
            universe_id,
            loc_id,
            display_name=body.display_name or loc_id,
            environment_traits=body.environment_traits or "",
            lighting_default=body.lighting_default or "",
        )
    except FileExistsError as exc:
        raise HTTPException(409, "location already exists") from exc
    return _universe_detail(universe_id)


@app.post(
    "/v1/cinema/universes/{universe_id}/locations/{loc_id}/plate",
    dependencies=[Depends(require_bearer)],
)
def create_location_plate(universe_id: str, loc_id: str) -> dict[str, Any]:
    from services.universe.location_plate import generate_location_plate

    apply_runtime_credentials(resolve_active_channel())
    universe_id = _require_safe_id(universe_id, kind="universe")
    loc_id = _require_safe_id(loc_id, kind="location")
    try:
        rel = generate_location_plate(universe_id, loc_id)
    except FileNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    return {"universe_id": universe_id, "location_id": loc_id, "reference_image": rel}


# ── Casting Director & Story Mandate Plane (Phase M10) ──────────────────────


@app.get("/v1/cinema/universes/{universe_id}/casting/ledger", dependencies=[Depends(require_bearer)])
def get_casting_ledger(universe_id: str) -> dict[str, Any]:
    from services.universe.registry import UniverseRegistry

    universe_id = _require_safe_id(universe_id, kind="universe")
    reg = UniverseRegistry()
    try:
        bible = reg.load_bible(universe_id)
    except FileNotFoundError as exc:
        raise HTTPException(404, "universe not found") from exc
    return {
        "universe_id": universe_id,
        "auto_cast_policy": bible.auto_cast_policy,
        "events": reg.read_casting_ledger(universe_id),
    }


@app.put("/v1/cinema/universes/{universe_id}/casting/policy", dependencies=[Depends(require_bearer)])
def put_casting_policy(universe_id: str, body: CastPolicyBody) -> dict[str, Any]:
    from services.universe.registry import UniverseRegistry

    universe_id = _require_safe_id(universe_id, kind="universe")
    reg = UniverseRegistry()
    try:
        saved = reg.set_auto_cast_policy(universe_id, body.policy)
    except FileNotFoundError as exc:
        raise HTTPException(404, "universe not found") from exc
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    return {"universe_id": universe_id, "auto_cast_policy": saved}


@app.get("/v1/cinema/universes/{universe_id}/casting/sessions", dependencies=[Depends(require_bearer)])
def list_casting_sessions_route(universe_id: str) -> dict[str, Any]:
    from services.cinema.casting_director import list_casting_sessions

    universe_id = _require_safe_id(universe_id, kind="universe")
    return {"sessions": list_casting_sessions(universe_id)}


@app.get(
    "/v1/cinema/universes/{universe_id}/casting/sessions/{session_id}",
    dependencies=[Depends(require_bearer)],
)
def get_casting_session_route(universe_id: str, session_id: str) -> dict[str, Any]:
    from services.cinema.casting_director import load_casting_session

    universe_id = _require_safe_id(universe_id, kind="universe")
    session_id = _require_safe_id(session_id, kind="session")
    return load_casting_session(universe_id, session_id)


@app.post(
    "/v1/cinema/universes/{universe_id}/casting/sessions/{session_id}/message",
    dependencies=[Depends(require_bearer)],
)
def post_casting_message_route(universe_id: str, session_id: str, body: CastingMessageBody) -> dict[str, Any]:
    from services.cinema.casting_director import send_casting_message

    apply_runtime_credentials(resolve_active_channel())
    universe_id = _require_safe_id(universe_id, kind="universe")
    session_id = _require_safe_id(session_id, kind="session")
    try:
        return send_casting_message(universe_id, session_id=session_id, user_message=body.message)
    except FileNotFoundError as exc:
        raise HTTPException(404, "universe not found") from exc


@app.post("/v1/cinema/universes/{universe_id}/casting/lock", dependencies=[Depends(require_bearer)])
def post_casting_lock_route(universe_id: str, body: CastingLockBody) -> dict[str, Any]:
    from services.cinema.casting_director import lock_proposal

    universe_id = _require_safe_id(universe_id, kind="universe")
    try:
        return lock_proposal(
            universe_id,
            body.proposal,
            locked_by="creator",
            generate_assets=body.generate_assets,
        )
    except FileNotFoundError as exc:
        raise HTTPException(404, "universe not found") from exc
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@app.patch(
    "/v1/cinema/universes/{universe_id}/characters/{char_id}/status",
    dependencies=[Depends(require_bearer)],
)
def patch_character_lifecycle(universe_id: str, char_id: str, body: CharacterLifecycleBody) -> dict[str, Any]:
    from services.universe.registry import UniverseRegistry

    universe_id = _require_safe_id(universe_id, kind="universe")
    char_id = _require_safe_id(char_id, kind="character")
    reg = UniverseRegistry()
    try:
        sheet = reg.set_character_lifecycle(
            universe_id,
            char_id,
            cast_status=body.cast_status,
            role=body.role,
            authority=body.authority,
            pinned=body.pinned,
            departed_in=body.departed_in,
        )
        reg.append_casting_event(
            universe_id,
            {
                "action": "status_changed",
                "target_id": char_id,
                "locked_by": "creator",
                "cast_status": sheet.cast_status,
                "role": sheet.role,
                "episode_ref": body.departed_in,
                "note": f"pinned={sheet.pinned} authority={sheet.authority}",
            },
        )
    except FileNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    return {
        "id": sheet.id,
        "cast_status": sheet.cast_status,
        "role": sheet.role,
        "authority": sheet.authority,
        "pinned": sheet.pinned,
    }


@app.post(
    "/v1/cinema/universes/{universe_id}/characters/{char_id}/model/approve",
    dependencies=[Depends(require_bearer)],
)
def approve_character_model(universe_id: str, char_id: str, body: ModelApprovalBody) -> dict[str, Any]:
    from services.universe.registry import UniverseRegistry

    universe_id = _require_safe_id(universe_id, kind="universe")
    char_id = _require_safe_id(char_id, kind="character")
    reg = UniverseRegistry()
    try:
        sheet = reg.set_character_model_approval(
            universe_id, char_id, approved=body.approved, note=body.note
        )
        reg.append_casting_event(
            universe_id,
            {
                "action": "model_approved" if body.approved else "model_rejected",
                "target_id": char_id,
                "locked_by": "creator",
                "note": body.note,
            },
        )
    except FileNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    return {
        "id": sheet.id,
        "canon_approval_status": sheet.canon_approval_status,
        "canon_approval_note": sheet.canon_approval_note,
    }


@app.get(
    "/v1/cinema/universes/{universe_id}/characters/{char_id}/assets/{filename}",
    dependencies=[Depends(require_bearer)],
)
def get_character_asset(universe_id: str, char_id: str, filename: str) -> FileResponse:
    from services.universe.registry import UniverseRegistry

    universe_id = _require_safe_id(universe_id, kind="universe")
    _require_safe_id(char_id, kind="character")
    if "/" in filename or "\\" in filename or ".." in filename or filename.startswith("."):
        raise HTTPException(400, "invalid asset filename")
    if Path(filename).suffix.lower() not in (".png", ".jpg", ".jpeg", ".webp"):
        raise HTTPException(400, "unsupported image asset extension")
    reg = UniverseRegistry()
    refs_dir = (reg.universe_path(universe_id) / "characters" / "refs").resolve()
    candidate = (refs_dir / filename).resolve()
    try:
        candidate.relative_to(refs_dir)
    except ValueError as exc:
        raise HTTPException(400, "invalid asset path") from exc
    if not candidate.is_file():
        raise HTTPException(404, "asset not found")
    return FileResponse(candidate)


@app.get("/v1/cinema/universes/{universe_id}/plot-mandates", dependencies=[Depends(require_bearer)])
def list_plot_mandates_route(universe_id: str) -> dict[str, Any]:
    from services.universe.registry import UniverseRegistry

    universe_id = _require_safe_id(universe_id, kind="universe")
    mandates = UniverseRegistry().list_plot_mandates(universe_id)
    return {
        "mandates": [
            {
                "id": m.id,
                "summary": m.summary,
                "scope": m.scope,
                "status": m.status,
                "authority": m.authority,
                "episode_ref": m.episode_ref,
                "created_at": m.created_at,
            }
            for m in mandates
        ]
    }


@app.post("/v1/cinema/universes/{universe_id}/plot-mandates", dependencies=[Depends(require_bearer)])
def create_plot_mandate_route(universe_id: str, body: PlotMandateCreate) -> dict[str, Any]:
    from services.universe.registry import UniverseRegistry

    universe_id = _require_safe_id(universe_id, kind="universe")
    reg = UniverseRegistry()
    try:
        reg.load_bible(universe_id)
        reg.add_plot_mandate(
            universe_id,
            summary=body.summary,
            scope=body.scope,
            authority="creator",
            episode_ref=body.episode_ref,
        )
    except FileNotFoundError as exc:
        raise HTTPException(404, "universe not found") from exc
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    return list_plot_mandates_route(universe_id)


@app.patch(
    "/v1/cinema/universes/{universe_id}/plot-mandates/{mandate_id}",
    dependencies=[Depends(require_bearer)],
)
def patch_plot_mandate_route(universe_id: str, mandate_id: str, body: PlotMandateUpdate) -> dict[str, Any]:
    from services.universe.registry import UniverseRegistry

    universe_id = _require_safe_id(universe_id, kind="universe")
    try:
        UniverseRegistry().update_plot_mandate_status(universe_id, mandate_id, body.status)
    except KeyError as exc:
        raise HTTPException(404, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    return list_plot_mandates_route(universe_id)


@app.get("/v1/channels", dependencies=[Depends(require_bearer)])
def list_channels() -> dict[str, Any]:
    return {
        "channels": discover_channels(),
        "active_channel": resolve_active_channel(),
    }


@app.post("/v1/channels", dependencies=[Depends(require_bearer)])
def create_channel_route(body: ChannelCreate) -> dict[str, Any]:
    from services.storage.channel_credentials import ChannelCredentialError, create_channel

    try:
        return create_channel(body.channel)
    except ChannelCredentialError as exc:
        raise HTTPException(400, str(exc)) from exc


@app.put("/v1/channels/active", dependencies=[Depends(require_bearer)])
def activate_channel(body: ChannelActivate) -> dict[str, Any]:
    from core.state import state
    from services.storage.channel_credentials import ChannelCredentialError, normalize_channel

    try:
        ch = normalize_channel(body.channel)
    except ChannelCredentialError as exc:
        raise HTTPException(400, str(exc)) from exc
    os.environ["CLAWUPLOAD_ACTIVE_CHANNEL"] = ch
    state.set("active_configurations.active_channel_id", ch)
    apply_runtime_credentials(ch)
    return {"active_channel": ch}


@app.get("/v1/catalog/channels", dependencies=[Depends(require_bearer)])
def catalog_channels() -> dict[str, Any]:
    from core.config import get_all_shorts_channels

    return {"channels": get_all_shorts_channels()}


@app.get("/v1/catalog/niches", dependencies=[Depends(require_bearer)])
def catalog_niches() -> dict[str, Any]:
    from core.config import get_all_long_niches

    return {"niches": get_all_long_niches()}


@app.get("/v1/catalog/playlists", dependencies=[Depends(require_bearer)])
def catalog_playlists(channel: str | None = None) -> dict[str, Any]:
    from services.control_plane.channel_playlists import load_channel_playlists

    active = _norm_channel(channel or resolve_active_channel())
    return load_channel_playlists(active)


@app.put("/v1/catalog/playlists/{kind}/{key}", dependencies=[Depends(require_bearer)])
def update_catalog_playlist(
    kind: str,
    key: str,
    body: PlaylistUpdateBody,
    channel: str | None = None,
) -> dict[str, Any]:
    from core.config import update_playlist_profile
    from services.control_plane.channel_playlists import update_channel_playlist

    active = _norm_channel(channel)
    try:
        if active:
            updated = update_channel_playlist(active, kind, key, body.updates)
        else:
            updated = update_playlist_profile(kind, key, body.updates)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    return {"playlist": updated, "channel": active}


@app.get("/v1/catalog/music", dependencies=[Depends(require_bearer)])
def catalog_music() -> dict[str, Any]:
    from core.constants import MUSIC_BASE_DIR

    root = Path(MUSIC_BASE_DIR)
    tracks: list[str] = []
    if root.is_dir():
        for path in sorted(root.rglob("*")):
            if path.is_file() and path.suffix.lower() in (".mp3", ".wav", ".m4a", ".ogg"):
                tracks.append(path.relative_to(root).as_posix())
    return {"tracks": tracks}


@app.get("/v1/topics", dependencies=[Depends(require_bearer)])
def list_topics(channel: str) -> dict[str, Any]:
    from services.content.topic_store import list_topics_audit

    return list_topics_audit(channel)


@app.get("/v1/topics/audit", dependencies=[Depends(require_bearer)])
def topics_audit(channel: str) -> dict[str, Any]:
    from services.content.topic_store import list_topics_audit

    data = list_topics_audit(channel)
    return {
        "channel": data["channel"],
        "pending_count": data["pending_count"],
        "processed_count": data["processed_count"],
        "exhausted": data["exhausted"],
    }


@app.get("/v1/topics/long", dependencies=[Depends(require_bearer)])
def list_long_topics_route(niche: str, channel: str | None = None) -> dict[str, Any]:
    from services.content.topic_store import list_long_topics_audit

    return list_long_topics_audit(niche, channel=_norm_channel(channel))


@app.post("/v1/topics/long", dependencies=[Depends(require_bearer)])
def create_long_topic_route(body: LongTopicCreate) -> dict[str, Any]:
    from services.content.topic_store import add_long_topic, list_long_topics_audit

    ch = _norm_channel(body.channel)
    add_long_topic(body.niche, body.topic_text, channel=ch)
    return list_long_topics_audit(body.niche, channel=ch)


@app.post("/v1/topics/long/curate", dependencies=[Depends(require_bearer)])
def curate_long_topics_route(body: LongTopicCurate) -> dict[str, Any]:
    from services.content.topic_curator import curate_long_topics
    from services.content.topic_store import list_long_topics_audit

    ch = _norm_channel(body.channel or resolve_active_channel())
    apply_runtime_credentials(ch)
    added = curate_long_topics(body.niche, count=body.count, duration_minutes=body.duration_minutes, channel=ch)
    audit = list_long_topics_audit(body.niche, channel=ch)
    return {"added": added, **audit}


@app.post("/v1/topics", dependencies=[Depends(require_bearer)])
def create_topic(body: TopicCreate) -> dict[str, Any]:
    from services.content.topic_store import add_topic, list_topics_audit

    add_topic(body.channel, body.topic_text)
    return list_topics_audit(body.channel)


@app.patch("/v1/topics/{topic_hash}", dependencies=[Depends(require_bearer)])
def edit_topic(topic_hash: str, body: TopicEdit) -> dict[str, Any]:
    from services.content.topic_store import list_topics_audit, update_topic

    try:
        update_topic(body.channel, topic_hash, body.topic_text)
    except KeyError as exc:
        raise HTTPException(404, str(exc)) from exc
    return list_topics_audit(body.channel)


@app.delete("/v1/topics/{topic_hash}", dependencies=[Depends(require_bearer)])
def remove_topic(topic_hash: str, channel: str) -> dict[str, Any]:
    from services.content.topic_store import delete_topic, list_topics_audit

    try:
        delete_topic(channel, topic_hash)
    except KeyError as exc:
        raise HTTPException(404, str(exc)) from exc
    return list_topics_audit(channel)


@app.post("/v1/topics/{topic_hash}/unmark", dependencies=[Depends(require_bearer)])
def unmark_topic(topic_hash: str, channel: str) -> dict[str, Any]:
    from services.content.topic_store import list_topics_audit, unmark_processed

    try:
        unmark_processed(channel, topic_hash)
    except KeyError as exc:
        raise HTTPException(404, str(exc)) from exc
    return list_topics_audit(channel)


@app.get("/v1/runs", dependencies=[Depends(require_bearer)])
def list_runs(channel: str | None = None) -> dict[str, Any]:
    from services.control_plane.run_registry import list_runs as _list, run_to_dict

    want = _norm_channel(channel)
    rows = _list()
    if want is not None:
        rows = [r for r in rows if _norm_channel(r.channel) == want]
    return {"runs": [run_to_dict(r) for r in rows]}


@app.post("/v1/runs", dependencies=[Depends(require_bearer)])
def start_run(body: ProduceRunRequest) -> dict[str, Any]:
    from services.control_plane.run_registry import create_run, run_to_dict, update_run
    from services.storage.channel_credentials import (
        ChannelCredentialError,
        build_channel_process_env,
        normalize_channel,
    )

    try:
        channel = normalize_channel(body.channel)
    except ChannelCredentialError as exc:
        raise HTTPException(400, str(exc)) from exc
    if not channel_oauth_ready(channel):
        raise HTTPException(422, detail=f"YouTube OAuth missing for channel {channel}")

    # Allow concurrent different channels; block only duplicate active run on the SAME channel.
    with _PROCS_LOCK:
        existing = _ACTIVE_CHANNEL_PROCS.get(channel)
        if existing is not None and existing.poll() is None:
            raise HTTPException(
                409,
                detail=f"A pipeline run is already active for channel {channel}",
            )

        pipeline = (body.pipeline or "shorts").strip().lower()
        rec = create_run(pipeline, channel=channel)
        payload = {
            "run_id": rec.run_id,
            "pipeline": pipeline,
            "channel": channel,
            "topic": body.topic,
            "prompt_override": body.prompt_override,
            "from_file": body.from_file and not body.topic,
            "niche": body.niche,
            "num_scenes": body.num_scenes,
            "num_images": body.num_images,
            "include_music": body.include_music,
            "music_path": body.music_path,
            "dry_run": body.dry_run,
        }
        env = build_channel_process_env(channel)
        env["PYTHONPATH"] = str(_REPO_ROOT / "app")
        env["CLAWUPLOAD_RUN_ID"] = rec.run_id
        if os.getenv("CLAWUPLOAD_TRACE_DIR"):
            env["CLAWUPLOAD_TRACE_DIR"] = os.environ["CLAWUPLOAD_TRACE_DIR"]
        try:
            proc = subprocess.Popen(
                [sys.executable, "-m", "control_api.run_worker", "--payload", json.dumps(payload)],
                env=env,
                cwd=str(_REPO_ROOT),
            )
            _ACTIVE_CHANNEL_PROCS[channel] = proc
        except Exception as exc:
            update_run(rec.run_id, status="failed", error=str(exc))
            raise HTTPException(500, detail=f"Could not launch channel worker: {exc}") from exc

    return run_to_dict(rec)


@app.get("/v1/runs/{run_id}", dependencies=[Depends(require_bearer)])
def get_run_status(run_id: str, channel: str | None = None) -> dict[str, Any]:
    from services.control_plane.run_registry import get_run, run_to_dict

    rec = get_run(run_id)
    if not rec:
        raise HTTPException(404, "run not found")
    _assert_run_owner(run_id, channel)
    return run_to_dict(rec)


@app.get("/v1/runs/{run_id}/trace", dependencies=[Depends(require_bearer)])
def get_run_trace(run_id: str, event_type: str | None = None, channel: str | None = None) -> dict[str, Any]:
    from services.observability.run_trace import load_run_trace

    trace = load_run_trace(run_id, event_type=event_type)
    if trace is None:
        raise HTTPException(404, "trace not found")
    _assert_run_owner(run_id, channel)
    return trace


@app.get("/v1/workflows/runs", dependencies=[Depends(require_bearer)])
def workflows_list_runs(
    channel: str | None = None,
    include_unscoped: bool = False,
    pipeline: str | None = None,
    limit: int = 50,
) -> dict[str, Any]:
    from services.control_plane.graph_inspector import list_workflow_runs

    with _PROCS_LOCK:
        active_channels = {
            ch for ch, proc in _ACTIVE_CHANNEL_PROCS.items() if proc.poll() is None
        }
    rows = list_workflow_runs(
        channel=channel,
        include_unscoped=include_unscoped,
        pipeline=pipeline,
        limit=max(1, min(200, int(limit))),
        active_channels=active_channels,
    )
    return {"runs": rows}


@app.get("/v1/workflows/{run_id}/graph", dependencies=[Depends(require_bearer)])
def workflows_get_graph(
    run_id: str,
    universe_id: str | None = None,
    channel: str | None = None,
) -> dict[str, Any]:
    from services.control_plane.graph_inspector import inspect_workflow_graph

    _assert_run_owner(run_id, channel)
    with _PROCS_LOCK:
        active_channels = {
            ch for ch, proc in _ACTIVE_CHANNEL_PROCS.items() if proc.poll() is None
        }
    try:
        payload = inspect_workflow_graph(
            run_id,
            universe_id=universe_id,
            active_channels=active_channels,
        )
    except ValueError as exc:
        raise HTTPException(400, detail=str(exc)) from exc
    if payload is None:
        raise HTTPException(404, detail="workflow run not found")
    want = _norm_channel(channel)
    if want is not None and _norm_channel(payload.get("channel")) != want:
        raise HTTPException(403, f"workflow '{run_id}' does not belong to channel {want}")
    return payload


@app.get("/v1/movie/estimate", dependencies=[Depends(require_bearer)])
def movie_cost_estimate(
    duration: float = 90.0,
    scene_count: int = 8,
    render_mode: str = "hybrid",
    resolution: str = "720p",
    talking_shot_ratio: float = 0.35,
    retake_multiplier: float = 1.5,
) -> dict[str, Any]:
    from services.cinema.cost_estimator import estimate_movie_cost
    from services.compute_hub.client import ComputeHubClient, should_route_to_hub
    from services.video.openrouter_video_generator import resolve_video_model

    hb = ComputeHubClient().read_heartbeat()
    hub_lipsync = (
        should_route_to_hub("musetalk_lipsync")
        and hb.online
        and (not hb.capabilities or "musetalk_lipsync" in hb.capabilities)
        and hb.profile != "free_tpu_v5e1"
    )
    est = estimate_movie_cost(
        duration_sec=duration,
        scene_count=scene_count,
        render_mode=render_mode,
        resolution=resolution,
        talking_shot_ratio=talking_shot_ratio,
        hub_online_lipsync=hub_lipsync,
        video_model=resolve_video_model(),
        retake_multiplier=retake_multiplier,
    )
    return est.to_dict()


def _read_config_values(channel: str | None) -> dict[str, Any]:
    from core.state import state

    state.reload()
    ch = (channel or resolve_active_channel() or "").strip().upper() or None
    out: dict[str, Any] = {}
    for key in CONFIG_ALLOWLIST:
        if key in GLOBAL_CONFIG_KEYS or not ch:
            out[key] = state.get(key)
        else:
            out[key] = state.get_channel_setting(ch, key)
    return out


@app.get("/v1/config", dependencies=[Depends(require_bearer)])
def get_config(channel: str | None = None) -> dict[str, Any]:
    return _read_config_values(channel)


@app.get("/v1/config/effective", dependencies=[Depends(require_bearer)])
def get_effective_config(channel: str | None = None) -> dict[str, Any]:
    ch = (channel or resolve_active_channel() or "").strip().upper() or None
    apply_runtime_credentials(ch)
    return build_effective_config(ch)


@app.patch("/v1/config", dependencies=[Depends(require_bearer)])
def patch_config(body: ConfigPatch) -> dict[str, Any]:
    from core.state import state
    from services.audio.voice_generator import normalize_voice_engine

    unknown = [k for k in body.values if k not in CONFIG_ALLOWLIST]
    if unknown:
        raise HTTPException(400, detail=f"keys not in allowlist: {unknown}")
    ch = (body.channel or resolve_active_channel() or "").strip().upper() or None
    for key, value in body.values.items():
        if key == "voice.provider" and value is not None:
            value = normalize_voice_engine(str(value))
        elif key == "voice.openrouter_tts_model" and isinstance(value, str):
            value = value.strip().removeprefix("openrouter:")
        if key in GLOBAL_CONFIG_KEYS or not ch:
            state.set(key, value)
        else:
            state.set_channel_setting(ch, key, value)
    return _read_config_values(ch)


@app.post("/v1/config/reset", dependencies=[Depends(require_bearer)])
def reset_config() -> dict[str, Any]:
    from core.state import state

    state.reset()
    return _read_config_values(None)


def _build_scheduler_payload(channel: str | None = None) -> dict[str, Any]:
    from core.state import state
    from scheduler.schedule_policy import (
        channel_status_label,
        compute_next_runs,
        effective_runs_today,
        get_channel_schedule,
        read_heartbeat,
    )
    from services.content.topic_store import list_topics_audit

    state.reload()
    sched = state.get("scheduler") or {}
    global_enabled = bool(sched.get("enabled", False))
    hb = read_heartbeat()
    hb_live = bool(hb.get("live"))
    hb_channels = hb.get("channels") or {}
    target_ch = (channel or resolve_active_channel() or "").strip().upper() or None

    all_names = sorted(
        set(discover_channels()) | set((sched.get("channels") or {}).keys()) | ({target_ch} if target_ch else set())
    )
    all_summaries: list[dict[str, Any]] = []
    for ch in all_names:
        ch_cfg = get_channel_schedule(sched, ch)
        topics_empty = False
        try:
            topics_empty = bool(list_topics_audit(ch).get("exhausted"))
        except Exception:
            topics_empty = False
        paused = bool(state.get_channel_setting(ch, "runtime_overrides.pause_all_uploads", False))
        label = channel_status_label(
            global_enabled=global_enabled,
            cfg=ch_cfg,
            heartbeat_live=hb_live,
            pause_all_uploads=paused,
            topics_exhausted=topics_empty,
        )
        hb_entry = hb_channels.get(ch) or {}
        next_list = compute_next_runs(ch_cfg, count=3) if global_enabled else []
        all_summaries.append(
            {
                "channel": ch,
                "enabled": bool(ch_cfg.get("enabled", False)),
                "status_label": label,
                "mode": ch_cfg.get("mode", "interval"),
                "interval_minutes": ch_cfg.get("interval_minutes", 360),
                "active_window": ch_cfg.get("active_window"),
                "keep_alive": ch_cfg.get("keep_alive"),
                "max_runs_per_day": int(ch_cfg.get("max_runs_per_day") or 0),
                "runs_today": effective_runs_today(ch_cfg),
                "next_runs": next_list,
                "last_run_at": hb_entry.get("last_run_at") or ch_cfg.get("last_run_at"),
                "last_error": hb_entry.get("last_error") or ch_cfg.get("last_error"),
            }
        )

    active_profile = get_channel_schedule(sched, target_ch) if target_ch else None
    active_summary = next((s for s in all_summaries if s["channel"] == target_ch), None)
    return {
        "enabled": global_enabled,  # global master kill-switch
        "running": hb_live and bool(hb.get("running")),
        "heartbeat_live": hb_live,
        "heartbeat_updated_at": hb.get("updated_at"),
        "channel": target_ch,
        "profile": active_profile,
        "status_label": (active_summary or {}).get("status_label", "Global off" if not global_enabled else "Disabled"),
        "next_runs": (active_summary or {}).get("next_runs", []),
        "runs_today": (active_summary or {}).get("runs_today", 0),
        "jobs": hb.get("jobs") or [],
        "all_channels": all_summaries,
    }


@app.get("/v1/scheduler", dependencies=[Depends(require_bearer)])
def scheduler_status(channel: str | None = None) -> dict[str, Any]:
    return _build_scheduler_payload(channel)


@app.post("/v1/scheduler", dependencies=[Depends(require_bearer)])
def scheduler_set(body: SchedulerBody) -> dict[str, Any]:
    from core.state import state

    state.set("scheduler.enabled", bool(body.enabled))
    return _build_scheduler_payload(None)


@app.put("/v1/scheduler/global", dependencies=[Depends(require_bearer)])
def scheduler_set_global(body: SchedulerBody) -> dict[str, Any]:
    from core.state import state

    state.set("scheduler.enabled", bool(body.enabled))
    return _build_scheduler_payload(None)


@app.put("/v1/scheduler", dependencies=[Depends(require_bearer)])
def scheduler_put_channel(body: ChannelSchedulePut) -> dict[str, Any]:
    from core.state import state
    from scheduler.schedule_policy import (
        ScheduleValidationError,
        get_channel_schedule,
        validate_channel_schedule,
    )
    from services.storage.channel_credentials import ChannelCredentialError, normalize_channel

    try:
        ch = normalize_channel(body.channel)
    except ChannelCredentialError as exc:
        raise HTTPException(400, str(exc)) from exc

    state.reload()
    merged = get_channel_schedule(state.get("scheduler") or {}, ch)
    merged["enabled"] = bool(body.enabled)
    merged["mode"] = body.mode
    merged["interval_minutes"] = body.interval_minutes
    merged["cron"] = body.cron
    if body.active_window is not None:
        merged["active_window"] = {**(merged.get("active_window") or {}), **body.active_window}
    if body.keep_alive is not None:
        merged["keep_alive"] = {**(merged.get("keep_alive") or {}), **body.keep_alive}
    merged["max_runs_per_day"] = body.max_runs_per_day
    merged["skip_if_paused"] = bool(body.skip_if_paused)

    try:
        validated = validate_channel_schedule(merged)
    except ScheduleValidationError as exc:
        raise HTTPException(400, str(exc)) from exc
    state.set(f"scheduler.channels.{ch}", validated)
    return _build_scheduler_payload(ch)


@app.get("/v1/channels/{channel}/credentials", dependencies=[Depends(require_bearer)])
def channel_credentials(channel: str) -> dict[str, Any]:
    from services.storage.channel_credentials import ChannelCredentialError, redacted_status

    try:
        return redacted_status(channel)
    except ChannelCredentialError as exc:
        raise HTTPException(400, str(exc)) from exc


@app.put("/v1/channels/{channel}/env", dependencies=[Depends(require_bearer)])
def channel_env_put(channel: str, body: ChannelEnvPut) -> dict[str, Any]:
    from services.storage.channel_credentials import (
        ChannelCredentialError,
        put_channel_env,
        redacted_status,
    )

    try:
        put_channel_env(channel, body.values)
        return redacted_status(channel)
    except ChannelCredentialError as exc:
        raise HTTPException(400, str(exc)) from exc


@app.delete("/v1/channels/{channel}/env/{key}", dependencies=[Depends(require_bearer)])
def channel_env_delete(channel: str, key: str) -> dict[str, Any]:
    from services.storage.channel_credentials import (
        ChannelCredentialError,
        delete_channel_env_key,
        redacted_status,
    )

    try:
        delete_channel_env_key(channel, key)
        return redacted_status(channel)
    except ChannelCredentialError as exc:
        raise HTTPException(400, str(exc)) from exc


@app.put("/v1/channels/{channel}/oauth-client", dependencies=[Depends(require_bearer)])
def channel_oauth_client(channel: str, body: OauthClientUpload) -> dict[str, Any]:
    from services.storage.channel_credentials import (
        ChannelCredentialError,
        put_oauth_client,
        redacted_status,
    )

    try:
        put_oauth_client(channel, body.client)
        return redacted_status(channel)
    except ChannelCredentialError as exc:
        raise HTTPException(400, str(exc)) from exc


@app.put("/v1/channels/{channel}/openrouter", dependencies=[Depends(require_bearer)])
def channel_openrouter(channel: str, body: ChannelOpenRouter) -> dict[str, Any]:
    from services.storage.channel_credentials import (
        ChannelCredentialError,
        put_openrouter_key,
        redacted_status,
    )

    try:
        put_openrouter_key(channel, body.OPENROUTER_API_KEY)
        return redacted_status(channel)
    except ChannelCredentialError as exc:
        raise HTTPException(400, str(exc)) from exc


@app.put("/v1/channels/{channel}/runpod", dependencies=[Depends(require_bearer)])
def channel_runpod_put(channel: str, body: ChannelRunPodBody) -> dict[str, Any]:
    from services.storage.channel_credentials import (
        ChannelCredentialError,
        put_runpod_key,
        redacted_status,
    )

    try:
        put_runpod_key(channel, body.api_key)
        return redacted_status(channel)
    except ChannelCredentialError as exc:
        raise HTTPException(400, str(exc)) from exc


@app.delete("/v1/channels/{channel}/runpod", dependencies=[Depends(require_bearer)])
def channel_runpod_delete(channel: str) -> dict[str, Any]:
    from services.storage.channel_credentials import (
        ChannelCredentialError,
        delete_runpod_key,
        redacted_status,
    )

    try:
        delete_runpod_key(channel)
        return redacted_status(channel)
    except ChannelCredentialError as exc:
        raise HTTPException(400, str(exc)) from exc


@app.put("/v1/channels/{channel}/r2", dependencies=[Depends(require_bearer)])
def channel_r2_put(channel: str, body: ChannelR2Body) -> dict[str, Any]:
    from services.storage.channel_credentials import (
        ChannelCredentialError,
        put_r2_credentials,
        redacted_status,
    )

    try:
        put_r2_credentials(
            channel,
            endpoint=body.endpoint,
            bucket=body.bucket,
            access_key_id=body.access_key_id,
            secret_access_key=body.secret_access_key,
        )
        return redacted_status(channel)
    except ChannelCredentialError as exc:
        raise HTTPException(400, str(exc)) from exc


@app.delete("/v1/channels/{channel}/r2", dependencies=[Depends(require_bearer)])
def channel_r2_delete(channel: str) -> dict[str, Any]:
    from services.storage.channel_credentials import (
        ChannelCredentialError,
        delete_r2_credentials,
        redacted_status,
    )

    try:
        delete_r2_credentials(channel)
        return redacted_status(channel)
    except ChannelCredentialError as exc:
        raise HTTPException(400, str(exc)) from exc


@app.get("/v1/runpod/status", dependencies=[Depends(require_bearer)])
def runpod_status_route(channel: str | None = None) -> dict[str, Any]:
    from core.state import state
    from services.runpod.watchdog import build_default_watchdog
    from services.storage.channel_credentials import (
        redacted_status,
        resolve_r2_config,
        resolve_runpod_api_key,
    )

    active = (channel or resolve_active_channel() or "").strip().upper() or None
    wd = build_default_watchdog(active)
    try:
        enforced = wd.check_and_enforce()
    except Exception:
        enforced = []
    pending = wd.mailbox.list_pending_jobs()
    cred = redacted_status(active) if active else {
        "runpod_present": bool(resolve_runpod_api_key(None)),
        "runpod_source": "env" if resolve_runpod_api_key(None) else "unset",
        "r2_configured": all(resolve_r2_config(None).values()),
        "r2_source": "env" if all(resolve_r2_config(None).values()) else "unset",
        "r2_bucket": resolve_r2_config(None).get("bucket", ""),
    }
    return {
        "channel": active,
        "provider": str(state.get("compute_provider") or "runpod"),
        "storage_mode": str(state.get("runpod.storage_mode") or "ephemeral"),
        "gpu_preference": str(state.get("runpod.gpu_preference") or "auto_value"),
        "prefer_spot": bool(state.get("runpod.prefer_spot", True)),
        "auto_launch_pod": bool(state.get("runpod.auto_launch_pod", False)),
        "auto_resume_spot": bool(state.get("runpod.auto_resume_spot", False)),
        "r2_keep_outputs_after_sync": bool(state.get("runpod.r2_keep_outputs_after_sync", False)),
        "max_session_usd": float(state.get("runpod.max_session_usd", 5.0)),
        "max_session_minutes": int(state.get("runpod.max_session_minutes", 90)),
        "idle_timeout_sec": int(state.get("runpod.idle_timeout_sec", 120)),
        "runpod_present": bool(cred.get("runpod_present")),
        "runpod_source": cred.get("runpod_source", "unset"),
        "r2_configured": bool(cred.get("r2_configured")),
        "r2_source": cred.get("r2_source", "unset"),
        "r2_bucket": cred.get("r2_bucket", ""),
        "pending_count": len(pending),
        "active_sessions": wd.active_sessions(channel=active),
        "enforced_actions": enforced,
        "heartbeat": wd.mailbox.read_heartbeat().__dict__,
    }


@app.get("/v1/runpod/plan", dependencies=[Depends(require_bearer)])
def runpod_plan_route(
    channel: str | None = None,
    gpu_key: str | None = None,
    spot: bool | None = None,
) -> dict[str, Any]:
    from core.state import state
    from services.runpod.api_client import pick_gpu_candidate
    from services.runpod.batch_planner import build_batch_plan
    from services.runpod.watchdog import build_default_watchdog

    active = (channel or resolve_active_channel() or "").strip().upper() or None
    wd = build_default_watchdog(active)
    jobs = wd.mailbox.list_pending_jobs()
    use_spot = bool(state.get("runpod.prefer_spot", True)) if spot is None else bool(spot)
    storage_mode = str(state.get("runpod.storage_mode") or "ephemeral")
    max_usd = float(state.get("runpod.max_session_usd", 5.0))
    pref = str(state.get("runpod.gpu_preference") or "auto_value")
    chosen = pick_gpu_candidate(gpu_key or pref, prefer_spot=use_spot)
    plan = build_batch_plan(
        jobs,
        gpu_key=str(chosen["key"]),
        spot=use_spot,
        storage_mode=storage_mode,
        max_session_usd=max_usd,
    )
    comparisons = [
        build_batch_plan(jobs, gpu_key=k, spot=use_spot, storage_mode=storage_mode, max_session_usd=max_usd).to_dict()
        for k in ("rtx_4090", "l40s", "h100_80gb")
    ]
    return {"plan": plan.to_dict(), "comparisons": comparisons}


@app.post("/v1/runpod/launch", dependencies=[Depends(require_bearer)])
def runpod_launch_route(body: RunPodLaunchBody) -> dict[str, Any]:
    from core.state import state
    from services.runpod.api_client import RunPodApiError
    from services.runpod.watchdog import build_default_watchdog
    from services.storage.channel_credentials import resolve_r2_config

    active = (body.channel or resolve_active_channel() or "").strip().upper() or None
    wd = build_default_watchdog(active)
    r2_cfg = resolve_r2_config(active)
    r2_env = {
        "R2_ENDPOINT": r2_cfg.get("endpoint", ""),
        "R2_BUCKET": r2_cfg.get("bucket", ""),
        "R2_ACCESS_KEY_ID": r2_cfg.get("access_key_id", ""),
        "R2_SECRET_ACCESS_KEY": r2_cfg.get("secret_access_key", ""),
    }
    try:
        return wd.launch_batch_session(
            channel=active,
            gpu_key=body.gpu_key,
            gpu_preference=str(state.get("runpod.gpu_preference") or "auto_value"),
            spot=bool(state.get("runpod.prefer_spot", True)) if body.spot is None else bool(body.spot),
            storage_mode=str(state.get("runpod.storage_mode") or "ephemeral"),
            max_session_usd=float(state.get("runpod.max_session_usd", 5.0)) if body.max_session_usd is None else float(body.max_session_usd),
            max_session_minutes=int(state.get("runpod.max_session_minutes", 90)) if body.max_session_minutes is None else int(body.max_session_minutes),
            idle_timeout_sec=int(state.get("runpod.idle_timeout_sec", 120)) if body.idle_timeout_sec is None else int(body.idle_timeout_sec),
            container_disk_gb=int(state.get("runpod.container_disk_gb", 80)),
            network_volume_id=str(state.get("runpod.network_volume_id") or ""),
            r2_env=r2_env,
        )
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    except RunPodApiError as exc:
        raise HTTPException(502, str(exc)) from exc


@app.post("/v1/runpod/stop", dependencies=[Depends(require_bearer)])
def runpod_stop_route(channel: str | None = None) -> dict[str, Any]:
    from services.runpod.watchdog import build_default_watchdog

    active = (channel or resolve_active_channel() or "").strip().upper() or None
    terminated = build_default_watchdog(active).emergency_stop_all()
    return {"terminated": terminated}


@app.get("/v1/runpod/history", dependencies=[Depends(require_bearer)])
def runpod_history_route(channel: str | None = None, limit: int = 25) -> dict[str, Any]:
    from services.runpod.watchdog import build_default_watchdog

    active = (channel or resolve_active_channel() or "").strip().upper() or None
    return {"sessions": build_default_watchdog(active).history(limit=limit, channel=active)}


@app.post("/v1/runpod/sync", dependencies=[Depends(require_bearer)])
def runpod_sync_route(channel: str | None = None) -> dict[str, Any]:
    from core.state import state
    from services.runpod.watchdog import build_default_watchdog

    active = (channel or resolve_active_channel() or "").strip().upper() or None
    wd = build_default_watchdog(active)
    cleanup = not bool(state.get("runpod.r2_keep_outputs_after_sync", False))
    dest_root = Path("output/runpod_outputs")
    pulled: list[str] = []
    for job in wd.mailbox.list_done_jobs():
        files = wd.mailbox.sync_outputs_to_local(job, dest_root / job.job_id, cleanup_remote=cleanup)
        pulled.extend(str(p) for p in files)
    return {"pulled_files": pulled, "cleaned_remote": cleanup}


class RunPodEnqueueBody(BaseModel):
    universe: str
    run_id: str
    dirty_only: bool = False
    resolution: str = "480p"
    channel: str | None = None


@app.post("/v1/runpod/enqueue", dependencies=[Depends(require_bearer)])
def runpod_enqueue_route(body: RunPodEnqueueBody) -> dict[str, Any]:
    from services.runpod.producer_bridge import enqueue_movie_batch
    from services.storage.channel_credentials import resolve_r2_config

    run_dir, _manifest = _assert_movie_run_owner(body.universe, body.run_id, body.channel)
    beat_path = run_dir / "beat_sheet.json"
    shot_path = run_dir / "shot_list.json"
    if not beat_path.is_file() or not shot_path.is_file():
        raise HTTPException(400, "run missing beat_sheet.json or shot_list.json")
    beat_sheet = json.loads(beat_path.read_text(encoding="utf-8"))
    shot_list = json.loads(shot_path.read_text(encoding="utf-8"))
    dirty = None
    edit_notes = None
    if body.dirty_only:
        notes_files = sorted(run_dir.glob("edit_notes_v*.json"))
        if notes_files:
            latest = json.loads(notes_files[-1].read_text(encoding="utf-8"))
            dirty = {int(x) for x in (latest.get("dirty_shots") or [])}
            edit_notes = list(latest.get("gpu_notes") or [])
    active = (body.channel or resolve_active_channel() or "").strip().upper() or None
    return enqueue_movie_batch(
        run_id=body.run_id,
        beat_sheet=beat_sheet,
        shot_list=shot_list,
        dirty_shots=dirty,
        edit_notes=edit_notes,
        resolution=body.resolution,
        r2_config=resolve_r2_config(active),
    )


@app.post("/v1/channels/{channel}/youtube/connect", dependencies=[Depends(require_bearer)])
def channel_youtube_connect(channel: str) -> dict[str, Any]:
    from services.storage.channel_credentials import ChannelCredentialError
    from services.youtube.oauth_connect import start_connect

    try:
        return start_connect(channel)
    except ChannelCredentialError as exc:
        raise HTTPException(400, str(exc)) from exc


@app.post("/v1/channels/{channel}/youtube/complete", dependencies=[Depends(require_bearer)])
def channel_youtube_complete(channel: str, body: YoutubeConnectComplete) -> dict[str, Any]:
    from services.storage.channel_credentials import ChannelCredentialError, redacted_status
    from services.youtube.oauth_connect import complete_connect

    try:
        complete_connect(channel, body.code, body.state)
        return redacted_status(channel)
    except ChannelCredentialError as exc:
        raise HTTPException(400, str(exc)) from exc
    except Exception as exc:
        raise HTTPException(400, f"YouTube login could not be completed: {exc}") from exc


@app.post("/v1/maintenance/cleanup", dependencies=[Depends(require_bearer)])
def maintenance_cleanup() -> dict[str, int]:
    from utils.run_cleanup import clear_pipeline_temps

    removed = clear_pipeline_temps()
    return {"removed": removed}


@app.get("/v1/diagrams", dependencies=[Depends(require_bearer)])
def list_diagrams() -> dict[str, Any]:
    svg_dir = _REPO_ROOT / "assets" / "svg_files"
    items = []
    if svg_dir.is_dir():
        for path in sorted(svg_dir.glob("*.svg")):
            items.append(
                {
                    "name": path.name,
                    "size_kb": round(path.stat().st_size / 1024, 1),
                    "path": f"assets/svg_files/{path.name}",
                }
            )
    return {"diagrams": items}


@app.get("/v1/diagrams/{filename}", dependencies=[Depends(require_bearer)])
def get_diagram_svg(filename: str) -> Response:
    import re

    if not re.fullmatch(r"[a-z0-9_]+\.svg", filename):
        raise HTTPException(400, detail="Invalid diagram filename")
    svg_dir = (_REPO_ROOT / "assets" / "svg_files").resolve()
    target = (svg_dir / filename).resolve()
    if not target.is_relative_to(svg_dir):
        raise HTTPException(400, detail="Invalid diagram path")
    if not target.is_file():
        raise HTTPException(404, detail="Diagram not found")
    return Response(
        content=target.read_bytes(),
        media_type="image/svg+xml",
        headers={
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, max-age=300",
        },
    )


@app.post("/v1/diagrams/sync", dependencies=[Depends(require_bearer)])
def sync_diagrams_route() -> dict[str, Any]:
    raise HTTPException(
        409,
        detail=(
            "Legacy scripts/sync_diagrams.py is disabled to protect the 12 Archify SVGs. "
            "Regenerate diagrams from assets/archify/candidates/*.json with Archify."
        ),
    )


def _movie_status_from_disk(universe_id: str, run_id: str) -> dict[str, Any]:
    run_dir = _movie_run_dir(universe_id, run_id)
    blocked = None
    qc = None
    manifest: dict[str, Any] = {}
    manifest_path = run_dir / "manifest.json"
    if manifest_path.is_file():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        blocked = manifest.get("blocked_reason")
    qc_path = run_dir / "qc_report.json"
    if qc_path.is_file():
        qc = json.loads(qc_path.read_text(encoding="utf-8"))
    approvals = None
    ap = run_dir / "approvals.json"
    if ap.is_file():
        approvals = json.loads(ap.read_text(encoding="utf-8"))
    return {
        "universe_id": universe_id,
        "run_id": run_id,
        "channel": _resolve_movie_run_channel(universe_id, manifest),
        "story_mode": manifest.get("story_mode"),
        "episode_number": manifest.get("episode_number"),
        "planned_episodes": manifest.get("planned_episodes"),
        "release_state": manifest.get("release_state") or ("completed" if (run_dir / "final.mp4").is_file() else "draft"),
        "blocked_reason": blocked,
        "qc_report": qc,
        "approvals": approvals,
        "has_final": (run_dir / "final.mp4").is_file(),
        "screenplay": (run_dir / "screenplay.md").is_file(),
        "render_mode": manifest.get("render_mode"),
        "profile": manifest.get("profile"),
        "characters": manifest.get("characters"),
        "outfits": manifest.get("outfits"),
        "cost_estimate": manifest.get("cost_estimate"),
        "cost_gate": manifest.get("cost_gate"),
        "spend_summary": manifest.get("spend_summary"),
        "lipsync_report": manifest.get("lipsync_report"),
        "voice_timbre_warning": bool(manifest.get("voice_timbre_warning", False)),
        "lipsync_pending_count": int(manifest.get("lipsync_pending_count") or 0),
    }


@app.get("/v1/movie/runs", dependencies=[Depends(require_bearer)])
def list_movie_runs(channel: str | None = None) -> dict[str, Any]:
    want = _norm_channel(channel)
    root = Path("output") / "movies"
    runs: list[dict[str, Any]] = []
    if root.is_dir():
        for uni in sorted(root.iterdir()):
            if not uni.is_dir():
                continue
            for run in sorted(uni.iterdir()):
                if run.is_dir():
                    item = _movie_status_from_disk(uni.name, run.name)
                    if want is not None and _norm_channel(item.get("channel")) != want:
                        continue
                    runs.append(item)
    return {"runs": runs}


@app.get("/v1/movie/runs/{universe_id}/{run_id}", dependencies=[Depends(require_bearer)])
def get_movie_run(universe_id: str, run_id: str, channel: str | None = None) -> dict[str, Any]:
    run_dir, _manifest = _assert_movie_run_owner(universe_id, run_id, channel)
    payload = _movie_status_from_disk(universe_id, run_id)
    sp = run_dir / "screenplay.md"
    if sp.is_file():
        payload["screenplay_md"] = sp.read_text(encoding="utf-8")[:16000]
    beat_path = run_dir / "beat_sheet.json"
    if beat_path.is_file():
        payload["beat_sheet"] = json.loads(beat_path.read_text(encoding="utf-8"))
    shots = run_dir / "shot_list.json"
    if shots.is_file():
        payload["shot_list"] = json.loads(shots.read_text(encoding="utf-8"))
    return payload


@app.post("/v1/movie/runs", dependencies=[Depends(require_bearer)])
def create_movie_run(body: MovieRunRequest) -> dict[str, Any]:
    from core.config import get_movie_pipeline_config
    from pipelines.movie_pipeline import MoviePipeline
    from services.control_plane.run_registry import create_run, run_to_dict, update_run
    from services.production_harness.capability_resolver import CapabilityResolver

    bible = _assert_universe_owner(body.universe, body.channel)
    if bible.story_mode in ("standalone", "limited_series") and bible.universe_status == "completed":
        raise HTTPException(
            409,
            detail=f"Universe '{body.universe}' is completed ({bible.story_mode}). Extend planned_episodes to add another episode.",
        )

    apply_runtime_credentials(body.channel)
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
    if body.render_mode in ("hybrid", "all_video"):
        cfg["render_mode"] = body.render_mode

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
        plot_prompt=body.plot_prompt,
    )
    rec = create_run("movie", channel=body.channel)
    rec_id = rec.run_id

    def _work() -> None:
        try:
            update_run(rec_id, status="running", stage="movie", result={"movie_run_id": pipeline.run_id})
            pipeline.run()
            disk = _movie_status_from_disk(body.universe, pipeline.run_id)
            status = "blocked_at_approval" if disk.get("blocked_reason") else (
                "review_only" if body.review_only else "rendered"
            )
            update_run(
                rec_id,
                status="completed",
                stage=status,
                result={"movie_run_id": pipeline.run_id, **disk},
            )
        except Exception as exc:
            update_run(rec_id, status="failed", error=str(exc))

    if body.async_run:
        threading.Thread(target=_work, daemon=True).start()
        out = run_to_dict(rec)
        out["movie_run_id"] = pipeline.run_id
        out["async"] = True
        return out

    _work()
    disk = _movie_status_from_disk(body.universe, pipeline.run_id)
    status = "blocked_at_approval" if disk.get("blocked_reason") else (
        "review_only" if body.review_only else "rendered"
    )
    return {"run_id": pipeline.run_id, "status": status, "blocked_reason": disk.get("blocked_reason")}


class RepairApprovalBody(BaseModel):
    approved: bool = True
    note: str = ""


@app.get("/v1/movie/runs/{universe_id}/{run_id}/edit-notes", dependencies=[Depends(require_bearer)])
def movie_edit_notes_route(universe_id: str, run_id: str) -> dict[str, Any]:
    run_dir = _movie_run_dir(universe_id, run_id)
    if not run_dir.is_dir():
        raise HTTPException(404, "run not found")
    notes_files = sorted(run_dir.glob("edit_notes_v*.json"))
    latest = json.loads(notes_files[-1].read_text(encoding="utf-8")) if notes_files else None
    tmap_path = run_dir / "timeline_map.json"
    tmap = json.loads(tmap_path.read_text(encoding="utf-8")) if tmap_path.is_file() else []
    manifest_path = run_dir / "manifest.json"
    cost_gate = None
    if manifest_path.is_file():
        cost_gate = json.loads(manifest_path.read_text(encoding="utf-8")).get("cost_gate")
    return {"edit_notes": latest, "timeline_map": tmap, "cost_gate": cost_gate}


@app.post("/v1/movie/runs/{universe_id}/{run_id}/review", dependencies=[Depends(require_bearer)])
def movie_review_route(universe_id: str, run_id: str) -> dict[str, Any]:
    from core.state import state
    from services.cinema.provider_cost_gate import resolve_effective_compute_provider
    from services.production_harness.review_loop import CinemaReviewLoop

    run_dir = _movie_run_dir(universe_id, run_id)
    if not run_dir.is_dir():
        raise HTTPException(404, "run not found")
    beat_path = run_dir / "beat_sheet.json"
    shot_path = run_dir / "shot_list.json"
    if not beat_path.is_file() or not shot_path.is_file():
        raise HTTPException(400, "run missing beat_sheet.json or shot_list.json")
    beat_sheet = json.loads(beat_path.read_text(encoding="utf-8"))
    shot_list = json.loads(shot_path.read_text(encoding="utf-8"))
    out = CinemaReviewLoop().start(
        run_id=run_id,
        run_dir=str(run_dir),
        clips_dir=f"temp/movies/{run_id}/clips",
        video_path=str(run_dir / "final.mp4"),
        beat_sheet=beat_sheet,
        shot_list=shot_list,
        auto_reedit_gpu=bool(state.get("cinema.auto_reedit_gpu", False)),
        max_review_passes=int(state.get("cinema.max_review_passes", 2)),
        compute_provider=resolve_effective_compute_provider(),
        draft_resolution=str(state.get("cinema.draft_resolution") or "480p"),
    )
    return {
        "phase": out.get("phase"),
        "pass_index": out.get("pass_index"),
        "verdict": out.get("verdict"),
        "dirty_shots": out.get("dirty_shots") or [],
        "cpu_notes": out.get("cpu_notes") or [],
        "gpu_notes": out.get("gpu_notes") or [],
        "repair_cost_gate": out.get("repair_cost_gate") or {},
    }


@app.post("/v1/movie/runs/{universe_id}/{run_id}/approve-repair", dependencies=[Depends(require_bearer)])
def movie_approve_repair_route(universe_id: str, run_id: str, body: RepairApprovalBody) -> dict[str, Any]:
    from services.production_harness.review_loop import CinemaReviewLoop

    run_dir = _movie_run_dir(universe_id, run_id)
    if not run_dir.is_dir():
        raise HTTPException(404, "run not found")
    try:
        out = CinemaReviewLoop().resume_after_repair_approval(
            run_id,
            approved=body.approved,
            note=body.note,
        )
    except KeyError as exc:
        raise HTTPException(404, str(exc)) from exc
    return {"phase": out.get("phase"), "pass_index": out.get("pass_index"), "dirty_shots": out.get("dirty_shots") or []}


@app.post("/v1/movie/runs/{universe_id}/{run_id}/approve", dependencies=[Depends(require_bearer)])
def approve_movie_stage(universe_id: str, run_id: str, body: ApproveRequest) -> dict[str, Any]:
    run_dir = _movie_run_dir(universe_id, run_id)
    if not run_dir.is_dir():
        raise HTTPException(404, "run not found")
    from services.control_plane.graph_inspector import get_graph_db_path, inspect_workflow_graph
    from services.production_harness.approvals import approve_stage

    data = approve_stage(str(run_dir), body.stage, note=body.note, rejected=body.rejected, by="api")
    resumed_phase: str | None = None
    if body.stage == "Story":
        try:
            inspected = inspect_workflow_graph(run_id, universe_id=universe_id)
            if inspected and inspected.get("gate_source") == "langgraph_interrupt" and inspected.get("waiting_gate") == "Story":
                from services.production_harness.crew_graph import CinemaCrewGraph

                out = CinemaCrewGraph(checkpoint_db=get_graph_db_path()).resume_after_story_approval(
                    run_id,
                    approved=not body.rejected,
                    note=body.note,
                )
                resumed_phase = str(out.get("phase") or "")
        except Exception:
            # Keep file-based approval intact; caller can see checkpoint state on refresh.
            resumed_phase = None
    return {"approvals": data, "resumed_phase": resumed_phase}


@app.put("/v1/movie/runs/{universe_id}/{run_id}/script", dependencies=[Depends(require_bearer)])
def update_movie_script_route(
    universe_id: str,
    run_id: str,
    body: MovieScriptEditBody,
) -> dict[str, Any]:
    from core.config import get_movie_pipeline_config
    from core.state import state
    from services.cinema.continuity_supervisor import audit_continuity
    from services.cinema.duration_budgeter import compute_budget
    from services.cinema.provider_cost_gate import evaluate_movie_cost_gate
    from services.cinema.scene_state import build_scene_state_ledger
    from services.cinema.shot_planner import build_shot_list
    from services.production_harness.screenplay import beat_sheet_to_screenplay_md
    from services.universe.registry import UniverseRegistry

    run_dir, manifest = _assert_movie_run_owner(universe_id, run_id, body.channel)
    if str(manifest.get("release_state") or "draft") in ("releasing", "released", "completed"):
        raise HTTPException(409, "cannot edit script after episode has been released")

    beat_path = run_dir / "beat_sheet.json"
    if not beat_path.is_file():
        raise HTTPException(404, "beat_sheet.json not found")
    beat_sheet = json.loads(beat_path.read_text(encoding="utf-8"))

    if body.title is not None:
        beat_sheet["title"] = body.title.strip()
    if body.premise is not None:
        beat_sheet["premise"] = body.premise.strip()
    if body.scenes is not None:
        beat_sheet["scenes"] = list(body.scenes)
        beat_sheet["scene_count"] = len(body.scenes)

    profile = str(manifest.get("profile") or "movie_16x9")
    cfg = dict(get_movie_pipeline_config(profile) or {})
    dur = float(cfg.get("duration_budget_sec") or 180.0)
    budget = compute_budget(dur, cfg)

    shot_list = build_shot_list(budget, beat_sheet)
    if body.shot_notes:
        for idx_key, note in body.shot_notes.items():
            try:
                sidx = int(idx_key)
            except ValueError:
                continue
            for shot in shot_list.get("scenes") or []:
                if int(shot.get("index", -1)) == sidx:
                    shot["director_note"] = str(note).strip()

    reg = UniverseRegistry()
    sheets = {}
    char_statuses: dict[str, str] = {}
    pinned: list[str] = []
    for cid in manifest.get("characters") or []:
        try:
            sheet = reg.load_character(universe_id, cid)
            sheets[cid] = sheet
            char_statuses[cid] = sheet.cast_status
            if sheet.pinned and sheet.authority == "creator":
                pinned.append(cid)
        except FileNotFoundError:
            continue

    scene_state_ledger = build_scene_state_ledger(beat_sheet, characters=sheets)
    continuity = audit_continuity(
        beat_sheet=beat_sheet,
        shot_list=shot_list,
        outfits=dict(manifest.get("outfits") or {}),
        character_statuses=char_statuses,
        pinned_characters=pinned,
        plot_mandates=list(manifest.get("plot_mandates_applied") or []) or None,
        state_ledger=scene_state_ledger,
    )
    render_mode = str(manifest.get("render_mode") or state.get("cinema.render_mode", "hybrid") or "hybrid")
    gate = evaluate_movie_cost_gate(
        duration_sec=dur,
        scene_count=len(beat_sheet.get("scenes") or []) or 1,
        render_mode=render_mode,
        resolution=str(state.get("cinema.draft_resolution") or "480p"),
    )
    manifest["continuity_status"] = continuity["status"]
    manifest["continuity_warnings"] = continuity.get("warnings") or []
    manifest["cost_estimate"] = gate.breakdown
    manifest["cost_gate"] = gate.to_dict()

    screenplay_md = (
        body.screenplay_md
        if body.screenplay_md is not None
        else beat_sheet_to_screenplay_md(beat_sheet, title=str(beat_sheet.get("title") or "Episode"))
    )

    _atomic_write_json(beat_path, beat_sheet)
    _atomic_write_json(run_dir / "shot_list.json", shot_list)
    _atomic_write_json(run_dir / "scene_state_ledger.json", scene_state_ledger)
    _atomic_write_json(run_dir / "continuity_report.json", continuity)
    _atomic_write_json(run_dir / "manifest.json", manifest)
    (run_dir / "screenplay.md").write_text(screenplay_md, encoding="utf-8")

    return {
        "beat_sheet": beat_sheet,
        "shot_list": shot_list,
        "screenplay_md": screenplay_md,
        "continuity_report": continuity,
        "cost_gate": gate.to_dict(),
        "release_state": manifest.get("release_state") or "draft",
    }


@app.post("/v1/movie/runs/{universe_id}/{run_id}/release", dependencies=[Depends(require_bearer)])
def release_movie_run_route(
    universe_id: str,
    run_id: str,
    body: MovieReleaseBody,
) -> dict[str, Any]:
    from core.config import get_movie_pipeline_config
    from pipelines.movie_pipeline import MoviePipeline
    from services.control_plane.graph_inspector import get_graph_db_path, inspect_workflow_graph
    from services.control_plane.run_registry import create_run, run_to_dict, update_run
    from services.production_harness.approvals import approve_stage

    run_dir, _ = _assert_movie_run_owner(universe_id, run_id, body.channel)
    with _MOVIE_RELEASE_LOCK:
        mp = run_dir / "manifest.json"
        manifest = json.loads(mp.read_text(encoding="utf-8")) if mp.is_file() else {}
        if str(manifest.get("release_state") or "draft") in ("releasing", "released", "completed"):
            raise HTTPException(409, "episode has already been released")
        manifest["release_state"] = "releasing"
        _atomic_write_json(mp, manifest)

    approve_stage(str(run_dir), "Story", note=body.note or "released", rejected=False, by="release_gate")
    approve_stage(str(run_dir), "CanonRefs", note="approved at release", rejected=False, by="release_gate")
    resumed_phase: str | None = None
    try:
        inspected = inspect_workflow_graph(run_id, universe_id=universe_id)
        if inspected and inspected.get("gate_source") == "langgraph_interrupt" and inspected.get("waiting_gate") == "Story":
            from services.production_harness.crew_graph import CinemaCrewGraph

            out = CinemaCrewGraph(checkpoint_db=get_graph_db_path()).resume_after_story_approval(
                run_id,
                approved=True,
                note=body.note or "released",
            )
            resumed_phase = str(out.get("phase") or "")
    except Exception:
        resumed_phase = None

    channel = _resolve_movie_run_channel(universe_id, manifest) or _norm_channel(body.channel) or "GENERAL"
    profile = str(manifest.get("profile") or "movie_16x9")
    chars = list(manifest.get("characters") or [])
    outfits = dict(manifest.get("outfits") or {})

    apply_runtime_credentials(channel)
    cfg = dict(get_movie_pipeline_config(profile))
    if manifest.get("render_mode") in ("hybrid", "all_video"):
        cfg["render_mode"] = manifest["render_mode"]

    pipeline = MoviePipeline(
        cfg,
        universe_id=universe_id,
        premise="release",
        channel=channel,
        characters=chars,
        outfits=outfits,
        profile=profile,
        run_id=run_id,
    )
    rec = create_run("movie", channel=channel)

    def _work() -> None:
        try:
            update_run(rec.run_id, status="running", stage="release_render")
            pipeline.run(resume=True)
            disk = _movie_status_from_disk(universe_id, run_id)
            update_run(rec.run_id, status="completed", stage=disk.get("release_state") or "rendered", result=disk)
        except Exception as exc:
            update_run(rec.run_id, status="failed", error=str(exc))

    threading.Thread(target=_work, daemon=True).start()
    resp = run_to_dict(rec)
    resp["movie_run_id"] = run_id
    resp["release_state"] = "releasing"
    resp["resumed_phase"] = resumed_phase
    return resp


@app.post("/v1/movie/runs/{universe_id}/{run_id}/resume", dependencies=[Depends(require_bearer)])
def resume_movie_run(universe_id: str, run_id: str, body: MovieResumeRequest) -> dict[str, Any]:
    from core.config import get_movie_pipeline_config
    from pipelines.movie_pipeline import MoviePipeline
    from services.control_plane.run_registry import create_run, run_to_dict, update_run

    run_dir = _movie_run_dir(universe_id, run_id)
    if not run_dir.is_dir():
        raise HTTPException(404, "run not found")
    apply_runtime_credentials(body.channel)
    cfg = dict(get_movie_pipeline_config(body.profile))
    manifest_path = run_dir / "manifest.json"
    if manifest_path.is_file():
        try:
            saved_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            if saved_manifest.get("render_mode") in ("hybrid", "all_video"):
                cfg["render_mode"] = saved_manifest["render_mode"]
        except Exception:
            pass
    pipeline = MoviePipeline(
        cfg,
        universe_id=universe_id,
        premise="resume",
        channel=body.channel,
        characters=body.characters,
        outfits=body.outfits,
        profile=body.profile,
        run_id=run_id,
    )
    rec = create_run("movie", channel=body.channel)

    def _work() -> None:
        try:
            update_run(rec.run_id, status="running", stage="resume")
            pipeline.run(resume=True)
            disk = _movie_status_from_disk(universe_id, run_id)
            update_run(rec.run_id, status="completed", stage="rendered", result=disk)
        except Exception as exc:
            update_run(rec.run_id, status="failed", error=str(exc))

    threading.Thread(target=_work, daemon=True).start()
    out = run_to_dict(rec)
    out["movie_run_id"] = run_id
    return out


if _CLIENT_DIST.is_dir() and (_CLIENT_DIST / "assets").is_dir():
    app.mount("/app/assets", StaticFiles(directory=str(_CLIENT_DIST / "assets")), name="client-assets")


@app.get("/")
def landing_page() -> FileResponse:
    landing = _CLIENT_DIST / "landing.html"
    if landing.is_file():
        return FileResponse(landing, headers={"Cache-Control": "no-cache"})
    index = _CLIENT_DIST / "index.html"
    if index.is_file():
        return FileResponse(index, headers={"Cache-Control": "no-cache"})
    raise HTTPException(404, "client not built; run npm run build in client/")


@app.get("/app")
@app.get("/app/")
@app.get("/app/{full_path:path}")
def client_spa(full_path: str = "") -> FileResponse:
    if full_path:
        candidate = _CLIENT_DIST / full_path
        if candidate.is_file():
            return FileResponse(candidate)
    index = _CLIENT_DIST / "index.html"
    if index.is_file():
        return FileResponse(index)
    raise HTTPException(404, "client not built; run npm run build in client/")


def load_dotenv_file(path: Path) -> int:
    """Populate missing os.environ entries from a .env file without overriding existing vars."""
    if not path.is_file():
        return 0
    loaded = 0
    for raw_line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export ") :].strip()
        if "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        if not key or key in os.environ:
            continue
        val = val.strip()
        if len(val) >= 2 and val[0] == val[-1] and val[0] in ("'", '"'):
            val = val[1:-1]
        os.environ[key] = val
        loaded += 1
    return loaded


def main() -> None:
    import uvicorn

    load_dotenv_file(_REPO_ROOT / ".env")
    port = int(os.getenv("CONTROL_API_PORT", "8080"))
    host = os.getenv("CONTROL_API_HOST", "0.0.0.0")
    uvicorn.run("control_api.main:app", host=host, port=port, reload=False)


if __name__ == "__main__":
    main()
