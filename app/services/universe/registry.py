from __future__ import annotations

import os
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

from core.logger import get_logger
from services.universe.schema import (
    CharacterSheet,
    LocationSheet,
    OutfitPreset,
    PlotMandate,
    SeriesArc,
    UniverseBible,
)

logger = get_logger(__name__)

DEFAULT_ROOT = Path("universes")
VALID_CAST_POLICIES = frozenset({"confirm_all", "auto_minor_only", "auto_all"})
VALID_CAST_STATUSES = frozenset({"active", "dormant", "departed", "deceased", "flashback_only"})
VALID_ROLES = frozenset({"lead", "recurring", "guest", "cameo"})
VALID_AUTHORITIES = frozenset({"creator", "ai_auto"})
VALID_MODEL_APPROVALS = frozenset({"pending", "approved", "rejected"})
VALID_MANDATE_SCOPES = frozenset({"next_episode", "series_arc", "universe"})
VALID_MANDATE_STATUSES = frozenset({"active", "fulfilled", "archived"})


def _atomic_write_yaml(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".uni_", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            yaml.safe_dump(payload, f, sort_keys=False)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_name, path)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class UniverseRegistry:
    def __init__(self, root: Path | None = None):
        self.root = root or DEFAULT_ROOT

    def universe_path(self, universe_id: str) -> Path:
        return self.root / universe_id

    def load_bible(self, universe_id: str) -> UniverseBible:
        path = self.universe_path(universe_id) / "universe.yaml"
        if not path.is_file():
            raise FileNotFoundError(f"universe not found: {universe_id}")
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        policy = str(data.get("auto_cast_policy") or "confirm_all").strip().lower()
        if policy not in VALID_CAST_POLICIES:
            policy = "confirm_all"
        return UniverseBible(
            id=universe_id,
            display_name=data.get("display_name", universe_id),
            schema_version=str(data.get("schema_version", "1")),
            default_aspect_ratio=data.get("default_aspect_ratio", "16:9"),
            style_prefix=data.get("style_prefix", ""),
            narrator_speaker_wav=data.get("narrator_speaker_wav"),
            default_music_path=data.get("default_music_path"),
            auto_cast_policy=policy,
        )

    def set_auto_cast_policy(self, universe_id: str, policy: str) -> str:
        clean = str(policy or "").strip().lower()
        if clean not in VALID_CAST_POLICIES:
            raise ValueError(f"invalid auto_cast_policy {policy!r}; use {sorted(VALID_CAST_POLICIES)}")
        path = self.universe_path(universe_id) / "universe.yaml"
        if not path.is_file():
            raise FileNotFoundError(f"universe not found: {universe_id}")
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        data["auto_cast_policy"] = clean
        _atomic_write_yaml(path, data)
        return clean

    def load_character(self, universe_id: str, char_id: str) -> CharacterSheet:
        path = self.universe_path(universe_id) / "characters" / f"{char_id}.yaml"
        if not path.is_file():
            raise FileNotFoundError(f"character {char_id} in {universe_id}")
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        outfits = {
            k: {"id": k, "description": v if isinstance(v, str) else v.get("description", "")}
            for k, v in (data.get("outfits") or {}).items()
        }
        role = str(data.get("role") or "recurring").strip().lower()
        cast_status = str(data.get("cast_status") or "active").strip().lower()
        authority = str(data.get("authority") or "creator").strip().lower()
        canon_status = str(data.get("canon_approval_status") or "pending").strip().lower()
        return CharacterSheet(
            id=char_id,
            display_name=data.get("display_name", char_id),
            immutable_traits=data.get("immutable_traits", ""),
            speaker_wav=data.get("speaker_wav"),
            voice_profile=str(data.get("voice_profile") or ""),
            voice_engine=str(data.get("voice_engine") or "qwen3_tts"),
            voice_preset=data.get("voice_preset"),
            reference_images=list(data.get("reference_images") or []),
            outfits={k: OutfitPreset(id=k, description=v["description"]) for k, v in outfits.items()},
            role=role if role in VALID_ROLES else "recurring",
            cast_status=cast_status if cast_status in VALID_CAST_STATUSES else "active",
            authority=authority if authority in VALID_AUTHORITIES else "creator",
            pinned=bool(data.get("pinned", False)),
            canon_approval_status=canon_status if canon_status in VALID_MODEL_APPROVALS else "pending",
            canon_approval_note=str(data.get("canon_approval_note") or ""),
            introduced_in=data.get("introduced_in"),
            last_seen_in=data.get("last_seen_in"),
            departed_in=data.get("departed_in"),
            personality_notes=str(data.get("personality_notes") or ""),
            relationships={str(k): str(v) for k, v in (data.get("relationships") or {}).items()},
        )

    def init_universe(
        self,
        universe_id: str,
        *,
        display_name: str | None = None,
        default_aspect_ratio: str = "16:9",
        style_prefix: str = "",
        auto_cast_policy: str = "confirm_all",
    ) -> Path:
        base = self.universe_path(universe_id)
        if (base / "universe.yaml").is_file():
            raise FileExistsError(universe_id)
        (base / "characters").mkdir(parents=True, exist_ok=True)
        (base / "spinoffs").mkdir(parents=True, exist_ok=True)
        clean_policy = auto_cast_policy if auto_cast_policy in VALID_CAST_POLICIES else "confirm_all"
        payload = {
            "display_name": display_name or universe_id,
            "schema_version": "1",
            "default_aspect_ratio": default_aspect_ratio,
            "style_prefix": style_prefix or "",
            "auto_cast_policy": clean_policy,
        }
        _atomic_write_yaml(base / "universe.yaml", payload)
        return base

    def add_character(
        self,
        universe_id: str,
        char_id: str,
        *,
        display_name: str | None = None,
        outfits: dict[str, str] | None = None,
        immutable_traits: str = "",
        voice_profile: str = "",
        voice_engine: str = "qwen3_tts",
        voice_preset: str | None = None,
        role: str = "recurring",
        cast_status: str = "active",
        authority: str = "creator",
        pinned: bool = False,
        introduced_in: str | None = None,
        personality_notes: str = "",
        relationships: dict[str, str] | None = None,
    ) -> Path:
        path = self.universe_path(universe_id) / "characters" / f"{char_id}.yaml"
        if path.is_file():
            raise FileExistsError(char_id)
        payload: dict[str, object] = {
            "display_name": display_name or char_id,
            "immutable_traits": immutable_traits or "",
            "voice_profile": voice_profile or "",
            "voice_engine": voice_engine or "qwen3_tts",
            "reference_images": [],
            "outfits": outfits or {"default": "casual look"},
            "role": role if role in VALID_ROLES else "recurring",
            "cast_status": cast_status if cast_status in VALID_CAST_STATUSES else "active",
            "authority": authority if authority in VALID_AUTHORITIES else "creator",
            "pinned": bool(pinned),
            "canon_approval_status": "pending",
            "canon_approval_note": "",
            "introduced_in": introduced_in,
            "last_seen_in": introduced_in,
            "departed_in": None,
            "personality_notes": personality_notes or "",
            "relationships": dict(relationships or {}),
        }
        if voice_preset:
            payload["voice_preset"] = voice_preset
        _atomic_write_yaml(path, payload)
        return path

    def set_character_voice(
        self,
        universe_id: str,
        char_id: str,
        *,
        speaker_wav: str | None = None,
        voice_profile: str | None = None,
        voice_engine: str | None = None,
        voice_preset: str | None = None,
    ) -> None:
        path = self.universe_path(universe_id) / "characters" / f"{char_id}.yaml"
        if not path.is_file():
            raise FileNotFoundError(f"character {char_id} in {universe_id}")
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        if speaker_wav is not None:
            data["speaker_wav"] = speaker_wav
        if voice_profile is not None:
            data["voice_profile"] = voice_profile
        if voice_engine is not None:
            data["voice_engine"] = voice_engine
        if voice_preset is not None:
            data["voice_preset"] = voice_preset
        _atomic_write_yaml(path, data)

    def add_character_outfit(self, universe_id: str, char_id: str, outfit_id: str, description: str) -> None:
        path = self.universe_path(universe_id) / "characters" / f"{char_id}.yaml"
        if not path.is_file():
            raise FileNotFoundError(f"character {char_id} in {universe_id}")
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        outfits = dict(data.get("outfits") or {})
        outfits[outfit_id] = description
        data["outfits"] = outfits
        _atomic_write_yaml(path, data)

    def set_character_lifecycle(
        self,
        universe_id: str,
        char_id: str,
        *,
        cast_status: str | None = None,
        role: str | None = None,
        authority: str | None = None,
        pinned: bool | None = None,
        last_seen_in: str | None = None,
        departed_in: str | None = None,
    ) -> CharacterSheet:
        """Update character lifecycle metadata (soft-retirement only; NEVER deletes YAML)."""
        path = self.universe_path(universe_id) / "characters" / f"{char_id}.yaml"
        if not path.is_file():
            raise FileNotFoundError(f"character {char_id} in {universe_id}")
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        if cast_status is not None:
            clean_st = cast_status.strip().lower()
            if clean_st not in VALID_CAST_STATUSES:
                raise ValueError(f"invalid cast_status: {cast_status!r}")
            data["cast_status"] = clean_st
        if role is not None:
            clean_role = role.strip().lower()
            if clean_role not in VALID_ROLES:
                raise ValueError(f"invalid role: {role!r}")
            data["role"] = clean_role
        if authority is not None:
            clean_auth = authority.strip().lower()
            if clean_auth not in VALID_AUTHORITIES:
                raise ValueError(f"invalid authority: {authority!r}")
            data["authority"] = clean_auth
        if pinned is not None:
            data["pinned"] = bool(pinned)
        if last_seen_in is not None:
            data["last_seen_in"] = last_seen_in
        if departed_in is not None:
            data["departed_in"] = departed_in
        _atomic_write_yaml(path, data)
        return self.load_character(universe_id, char_id)

    def set_character_model_approval(
        self,
        universe_id: str,
        char_id: str,
        *,
        approved: bool,
        note: str = "",
    ) -> CharacterSheet:
        """Record creator approval or rejection of a character's visual canon pack / model."""
        path = self.universe_path(universe_id) / "characters" / f"{char_id}.yaml"
        if not path.is_file():
            raise FileNotFoundError(f"character {char_id} in {universe_id}")
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        data["canon_approval_status"] = "approved" if approved else "rejected"
        data["canon_approval_note"] = str(note or "").strip()
        _atomic_write_yaml(path, data)
        return self.load_character(universe_id, char_id)

    def _casting_ledger_path(self, universe_id: str) -> Path:
        return self.universe_path(universe_id) / "casting_ledger.yaml"

    def read_casting_ledger(self, universe_id: str) -> list[dict[str, Any]]:
        path = self._casting_ledger_path(universe_id)
        if not path.is_file():
            return []
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        if isinstance(data, list):
            return [dict(item) for item in data if isinstance(item, dict)]
        if isinstance(data, dict):
            return [dict(item) for item in (data.get("events") or []) if isinstance(item, dict)]
        return []

    def append_casting_event(self, universe_id: str, event: dict[str, Any]) -> dict[str, Any]:
        entries = self.read_casting_ledger(universe_id)
        rec = {
            "event_id": str(event.get("event_id") or uuid.uuid4().hex[:12]),
            "ts": str(event.get("ts") or _now_iso()),
            "action": str(event.get("action") or "update"),
            "target_id": str(event.get("target_id") or ""),
            "locked_by": str(event.get("locked_by") or "creator"),
            "episode_ref": event.get("episode_ref"),
            "cast_status": event.get("cast_status"),
            "role": event.get("role"),
            "note": str(event.get("note") or ""),
        }
        entries.append(rec)
        _atomic_write_yaml(self._casting_ledger_path(universe_id), {"events": entries})
        return rec

    def _plot_mandates_path(self, universe_id: str) -> Path:
        return self.universe_path(universe_id) / "plot_mandates.yaml"

    def list_plot_mandates(
        self,
        universe_id: str,
        *,
        status: str | None = None,
    ) -> list[PlotMandate]:
        path = self._plot_mandates_path(universe_id)
        if not path.is_file():
            return []
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        rows = data.get("mandates") if isinstance(data, dict) else []
        out: list[PlotMandate] = []
        for item in rows or []:
            if not isinstance(item, dict) or not str(item.get("summary") or "").strip():
                continue
            st = str(item.get("status") or "active").strip().lower()
            if status and st != status:
                continue
            out.append(
                PlotMandate(
                    id=str(item.get("id") or ""),
                    summary=str(item.get("summary") or "").strip(),
                    scope=str(item.get("scope") or "next_episode"),
                    status=st if st in VALID_MANDATE_STATUSES else "active",
                    authority=str(item.get("authority") or "creator"),
                    episode_ref=item.get("episode_ref"),
                    created_at=str(item.get("created_at") or ""),
                )
            )
        return out

    def add_plot_mandate(
        self,
        universe_id: str,
        *,
        summary: str,
        mandate_id: str | None = None,
        scope: str = "next_episode",
        authority: str = "creator",
        episode_ref: str | None = None,
    ) -> PlotMandate:
        clean_summary = str(summary or "").strip()
        if not clean_summary:
            raise ValueError("plot mandate summary required")
        clean_scope = scope.strip().lower() if scope.strip().lower() in VALID_MANDATE_SCOPES else "next_episode"
        clean_auth = authority.strip().lower() if authority.strip().lower() in VALID_AUTHORITIES else "creator"
        existing = self.list_plot_mandates(universe_id)
        mid = (mandate_id or f"plot_{uuid.uuid4().hex[:8]}").strip()
        mandate = PlotMandate(
            id=mid,
            summary=clean_summary,
            scope=clean_scope,
            status="active",
            authority=clean_auth,
            episode_ref=episode_ref,
            created_at=_now_iso(),
        )
        rows = [
            {
                "id": m.id,
                "summary": m.summary,
                "scope": m.scope,
                "status": m.status,
                "authority": m.authority,
                "episode_ref": m.episode_ref,
                "created_at": m.created_at,
            }
            for m in (*existing, mandate)
        ]
        _atomic_write_yaml(self._plot_mandates_path(universe_id), {"mandates": rows})
        return mandate

    def update_plot_mandate_status(self, universe_id: str, mandate_id: str, status: str) -> PlotMandate:
        clean_status = str(status or "").strip().lower()
        if clean_status not in VALID_MANDATE_STATUSES:
            raise ValueError(f"invalid mandate status: {status!r}")
        mandates = self.list_plot_mandates(universe_id)
        found: PlotMandate | None = None
        rows: list[dict[str, Any]] = []
        for m in mandates:
            if m.id == mandate_id:
                m = PlotMandate(
                    id=m.id,
                    summary=m.summary,
                    scope=m.scope,
                    status=clean_status,
                    authority=m.authority,
                    episode_ref=m.episode_ref,
                    created_at=m.created_at,
                )
                found = m
            rows.append(
                {
                    "id": m.id,
                    "summary": m.summary,
                    "scope": m.scope,
                    "status": m.status,
                    "authority": m.authority,
                    "episode_ref": m.episode_ref,
                    "created_at": m.created_at,
                }
            )
        if found is None:
            raise KeyError(f"plot mandate not found: {mandate_id}")
        _atomic_write_yaml(self._plot_mandates_path(universe_id), {"mandates": rows})
        return found

    def add_location(
        self,
        universe_id: str,
        loc_id: str,
        *,
        display_name: str | None = None,
        environment_traits: str = "",
        lighting_default: str = "",
        time_of_day_variants: dict[str, str] | None = None,
    ) -> Path:
        path = self.universe_path(universe_id) / "locations" / f"{loc_id}.yaml"
        if path.is_file():
            raise FileExistsError(loc_id)
        payload = {
            "display_name": display_name or loc_id,
            "environment_traits": environment_traits or "",
            "lighting_default": lighting_default or "",
            "time_of_day_variants": time_of_day_variants or {},
            "reference_images": [],
        }
        _atomic_write_yaml(path, payload)
        return path

    def load_location(self, universe_id: str, loc_id: str) -> LocationSheet:
        path = self.universe_path(universe_id) / "locations" / f"{loc_id}.yaml"
        if not path.is_file():
            raise FileNotFoundError(f"location {loc_id} in {universe_id}")
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        return LocationSheet(
            id=loc_id,
            display_name=str(data.get("display_name") or loc_id),
            environment_traits=str(data.get("environment_traits") or ""),
            lighting_default=str(data.get("lighting_default") or ""),
            time_of_day_variants=dict(data.get("time_of_day_variants") or {}),
            reference_images=list(data.get("reference_images") or []),
        )

    def list_locations(self, universe_id: str) -> list[str]:
        folder = self.universe_path(universe_id) / "locations"
        if not folder.is_dir():
            return []
        return sorted(p.stem for p in folder.glob("*.yaml"))

    def add_location_reference(self, universe_id: str, loc_id: str, rel_path: str) -> None:
        path = self.universe_path(universe_id) / "locations" / f"{loc_id}.yaml"
        if not path.is_file():
            raise FileNotFoundError(f"location {loc_id} in {universe_id}")
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        refs = list(data.get("reference_images") or [])
        if rel_path not in refs:
            refs.append(rel_path)
        data["reference_images"] = refs
        _atomic_write_yaml(path, data)

    def list_characters(self, universe_id: str) -> list[str]:
        folder = self.universe_path(universe_id) / "characters"
        if not folder.is_dir():
            return []
        return sorted(p.stem for p in folder.glob("*.yaml"))

    def add_character_reference(self, universe_id: str, char_id: str, rel_path: str) -> None:
        path = self.universe_path(universe_id) / "characters" / f"{char_id}.yaml"
        if not path.is_file():
            raise FileNotFoundError(f"character {char_id} in {universe_id}")
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        refs = list(data.get("reference_images") or [])
        if rel_path not in refs:
            refs.append(rel_path)
        data["reference_images"] = refs
        _atomic_write_yaml(path, data)

    def add_series(
        self,
        universe_id: str,
        series_id: str,
        *,
        display_name: str | None = None,
        tone_shift: str = "",
    ) -> Path:
        path = self.universe_path(universe_id) / "spinoffs" / f"{series_id}.yaml"
        if path.is_file():
            raise FileExistsError(series_id)
        payload: dict[str, object] = {
            "display_name": display_name or series_id,
            "inherits_canon": True,
        }
        if tone_shift:
            payload["tone_shift"] = tone_shift
        _atomic_write_yaml(path, payload)
        return path

    def list_universes(self) -> list[str]:
        if not self.root.is_dir():
            return []
        return sorted(
            d.name for d in self.root.iterdir() if d.is_dir() and not d.name.startswith("_")
        )

    def list_series(self, universe_id: str) -> list[str]:
        spinoffs = self.universe_path(universe_id) / "spinoffs"
        if not spinoffs.is_dir():
            return []
        return sorted(p.stem for p in spinoffs.glob("*.yaml") if not p.name.startswith("_"))

    def load_series(self, universe_id: str, series_id: str) -> SeriesArc:
        path = self.universe_path(universe_id) / "spinoffs" / f"{series_id}.yaml"
        if not path.is_file():
            raise FileNotFoundError(series_id)
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        return SeriesArc(
            id=series_id,
            universe_id=universe_id,
            display_name=data.get("display_name", series_id),
            inherits_canon=bool(data.get("inherits_canon", True)),
            tone_shift=data.get("tone_shift", ""),
        )

    def sync_to_catalog(self, universe_id: str) -> None:
        """Register universe and series arcs via StudioCatalogPort."""
        try:
            from services.studio_catalog.api import get_studio_catalog
            from services.studio_catalog.domain.models import CinemaSeries, CinemaUniverse

            bible = self.load_bible(universe_id)
            cat = get_studio_catalog()
            root_path = str(self.universe_path(universe_id))
            cat.cinema_universes.upsert(
                CinemaUniverse(
                    id=bible.id,
                    display_name=bible.display_name,
                    root_path=root_path,
                    default_aspect_ratio=bible.default_aspect_ratio,
                    yaml_revision=bible.schema_version,
                )
            )
            spinoffs = self.universe_path(universe_id) / "spinoffs"
            if spinoffs.is_dir():
                for path in spinoffs.glob("*.yaml"):
                    series_id = path.stem
                    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
                    cat.cinema_series.upsert(
                        CinemaSeries(
                            id=series_id,
                            universe_id=universe_id,
                            display_name=data.get("display_name", series_id),
                            config_path=str(path),
                        )
                    )
            logger.info("Synced universe %s to cinema catalog", universe_id)
        except Exception as exc:
            logger.warning("Catalog sync skipped for %s: %s", universe_id, exc)
