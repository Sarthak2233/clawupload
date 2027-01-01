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
    EpisodeLogEntry,
    LocationSheet,
    OutfitPreset,
    PlotMandate,
    SeriesArc,
    SoundBible,
    UniverseBible,
    VisualLookBible,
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
VALID_STORY_MODES = frozenset({"standalone", "limited_series", "episodic"})
VALID_UNIVERSE_STATUSES = frozenset({"active", "completed", "archived"})


def _normalize_owner_channel(channel: str | None) -> str | None:
    cleaned = str(channel or "").strip().upper()
    return cleaned or None


def _normalize_story_config(
    story_mode: str | None,
    planned_episodes: int | None,
) -> tuple[str, int | None]:
    mode = str(story_mode or "episodic").strip().lower()
    if mode not in VALID_STORY_MODES:
        raise ValueError(f"invalid story_mode {story_mode!r}; use {sorted(VALID_STORY_MODES)}")
    if mode == "standalone":
        return mode, 1
    if mode == "limited_series":
        if planned_episodes is None:
            return mode, 2
        count = int(planned_episodes)
        if count < 1:
            raise ValueError("planned_episodes must be >= 1 for limited_series")
        return mode, count
    return mode, None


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
        raw_look_obj = data.get("visual_look")
        raw_look: dict[str, Any] = raw_look_obj if isinstance(raw_look_obj, dict) else {}
        look = VisualLookBible(
            color_palette={str(k): str(v) for k, v in (raw_look.get("color_palette") or {}).items()},
            grade_lut=str(raw_look.get("grade_lut") or ""),
            lens_kit=[str(x) for x in (raw_look.get("lens_kit") or [])],
            lighting_philosophy=str(raw_look.get("lighting_philosophy") or ""),
            contrast_key=str(raw_look.get("contrast_key") or ""),
            film_texture=str(raw_look.get("film_texture") or ""),
            negative_prompt=str(raw_look.get("negative_prompt") or ""),
            theme_tone=str(raw_look.get("theme_tone") or ""),
        )
        raw_sound_obj = data.get("sound_bible")
        raw_sound: dict[str, Any] = raw_sound_obj if isinstance(raw_sound_obj, dict) else {}
        sound = SoundBible(
            music_arc={str(k): str(v) for k, v in (raw_sound.get("music_arc") or {}).items()},
            default_ambient_db=float(raw_sound.get("default_ambient_db", -24.0)),
        )
        raw_mode = str(data.get("story_mode") or "episodic").strip().lower()
        story_mode = raw_mode if raw_mode in VALID_STORY_MODES else "episodic"
        raw_planned = data.get("planned_episodes")
        if story_mode == "standalone":
            planned: int | None = 1
        elif story_mode == "limited_series":
            planned = int(raw_planned) if raw_planned is not None else 2
        else:
            planned = None
        raw_status = str(data.get("universe_status") or "active").strip().lower()
        u_status = raw_status if raw_status in VALID_UNIVERSE_STATUSES else "active"
        return UniverseBible(
            id=universe_id,
            display_name=data.get("display_name", universe_id),
            schema_version=str(data.get("schema_version", "1")),
            default_aspect_ratio=data.get("default_aspect_ratio", "16:9"),
            style_prefix=data.get("style_prefix", ""),
            narrator_speaker_wav=data.get("narrator_speaker_wav"),
            default_music_path=data.get("default_music_path"),
            auto_cast_policy=policy,
            owner_channel=_normalize_owner_channel(data.get("owner_channel")),
            story_mode=story_mode,
            planned_episodes=planned,
            universe_status=u_status,
            visual_look=look,
            sound_bible=sound,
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
            physical_profile=str(data.get("physical_profile") or ""),
            signature_props=[str(x) for x in (data.get("signature_props") or [])],
            default_body_language=str(data.get("default_body_language") or ""),
        )

    def init_universe(
        self,
        universe_id: str,
        *,
        display_name: str | None = None,
        default_aspect_ratio: str = "16:9",
        style_prefix: str = "",
        auto_cast_policy: str = "confirm_all",
        owner_channel: str | None = None,
        story_mode: str = "episodic",
        planned_episodes: int | None = None,
    ) -> Path:
        mode, planned = _normalize_story_config(story_mode, planned_episodes)
        base = self.universe_path(universe_id)
        if (base / "universe.yaml").is_file():
            raise FileExistsError(universe_id)
        (base / "characters").mkdir(parents=True, exist_ok=True)
        (base / "spinoffs").mkdir(parents=True, exist_ok=True)
        clean_policy = auto_cast_policy if auto_cast_policy in VALID_CAST_POLICIES else "confirm_all"
        payload: dict[str, Any] = {
            "display_name": display_name or universe_id,
            "schema_version": "1",
            "default_aspect_ratio": default_aspect_ratio,
            "style_prefix": style_prefix or "",
            "auto_cast_policy": clean_policy,
            "story_mode": mode,
            "planned_episodes": planned,
            "universe_status": "active",
        }
        owner = _normalize_owner_channel(owner_channel)
        if owner is not None:
            payload["owner_channel"] = owner
        _atomic_write_yaml(base / "universe.yaml", payload)
        return base

    def assign_universe_channel(self, universe_id: str, channel: str) -> str:
        owner = _normalize_owner_channel(channel)
        if not owner:
            raise ValueError("channel is required")
        path = self.universe_path(universe_id) / "universe.yaml"
        if not path.is_file():
            raise FileNotFoundError(f"universe not found: {universe_id}")
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        data["owner_channel"] = owner
        _atomic_write_yaml(path, data)
        return owner

    def set_universe_status(self, universe_id: str, status: str) -> str:
        clean = str(status or "").strip().lower()
        if clean not in VALID_UNIVERSE_STATUSES:
            raise ValueError(f"invalid universe_status {status!r}; use {sorted(VALID_UNIVERSE_STATUSES)}")
        path = self.universe_path(universe_id) / "universe.yaml"
        if not path.is_file():
            raise FileNotFoundError(f"universe not found: {universe_id}")
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        data["universe_status"] = clean
        _atomic_write_yaml(path, data)
        return clean

    def extend_planned_episodes(self, universe_id: str, additional: int = 1) -> UniverseBible:
        add = max(1, int(additional))
        path = self.universe_path(universe_id) / "universe.yaml"
        if not path.is_file():
            raise FileNotFoundError(f"universe not found: {universe_id}")
        bible = self.load_bible(universe_id)
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        if bible.story_mode in ("standalone", "limited_series"):
            current = int(bible.planned_episodes or 1)
            new_planned = current + add
            data["story_mode"] = "limited_series" if new_planned > 1 else "standalone"
            data["planned_episodes"] = new_planned
        data["universe_status"] = "active"
        _atomic_write_yaml(path, data)
        return self.load_bible(universe_id)

    def episode_log_path(self, universe_id: str) -> Path:
        return self.universe_path(universe_id) / "episode_log.yaml"

    def read_episode_log(
        self,
        universe_id: str,
        *,
        series_id: str | None = None,
    ) -> list[EpisodeLogEntry]:
        path = self.episode_log_path(universe_id)
        if not path.is_file():
            return []
        raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        items = raw.get("episodes") if isinstance(raw, dict) else []
        out: list[EpisodeLogEntry] = []
        for rec in items or []:
            if not isinstance(rec, dict):
                continue
            if series_id is not None and rec.get("series_id") != series_id:
                continue
            out.append(
                EpisodeLogEntry(
                    episode_number=int(rec.get("episode_number") or 0),
                    run_id=str(rec.get("run_id") or ""),
                    title=str(rec.get("title") or ""),
                    premise=str(rec.get("premise") or ""),
                    summary=str(rec.get("summary") or ""),
                    ending_state=str(rec.get("ending_state") or ""),
                    cliffhanger=str(rec.get("cliffhanger") or ""),
                    characters_seen=[str(c) for c in (rec.get("characters_seen") or [])],
                    series_id=rec.get("series_id"),
                    created_at=str(rec.get("created_at") or ""),
                )
            )
        out.sort(key=lambda e: e.episode_number)
        return out

    def next_episode_number(self, universe_id: str, *, series_id: str | None = None) -> int:
        existing = self.read_episode_log(universe_id, series_id=series_id)
        if not existing:
            return 1
        return max(e.episode_number for e in existing) + 1

    def append_episode_log(self, universe_id: str, entry: EpisodeLogEntry) -> EpisodeLogEntry:
        bible = self.load_bible(universe_id)
        path = self.episode_log_path(universe_id)
        raw = yaml.safe_load(path.read_text(encoding="utf-8")) if path.is_file() else {}
        episodes: list[dict[str, Any]] = list((raw or {}).get("episodes") or []) if isinstance(raw, dict) else []
        for existing in episodes:
            if str(existing.get("run_id") or "") == str(entry.run_id):
                return EpisodeLogEntry(
                    episode_number=int(existing.get("episode_number") or 0),
                    run_id=str(existing.get("run_id") or ""),
                    title=str(existing.get("title") or ""),
                    premise=str(existing.get("premise") or ""),
                    summary=str(existing.get("summary") or ""),
                    ending_state=str(existing.get("ending_state") or ""),
                    cliffhanger=str(existing.get("cliffhanger") or ""),
                    characters_seen=[str(c) for c in (existing.get("characters_seen") or [])],
                    series_id=existing.get("series_id"),
                    created_at=str(existing.get("created_at") or ""),
                )
        scoped = [e for e in episodes if (entry.series_id is None or e.get("series_id") == entry.series_id)]
        ep_num = max((int(e.get("episode_number") or 0) for e in scoped), default=0) + 1
        saved = EpisodeLogEntry(
            episode_number=ep_num,
            run_id=str(entry.run_id),
            title=str(entry.title or ""),
            premise=str(entry.premise or ""),
            summary=str(entry.summary or ""),
            ending_state=str(entry.ending_state or ""),
            cliffhanger=str(entry.cliffhanger or ""),
            characters_seen=list(entry.characters_seen or []),
            series_id=entry.series_id,
            created_at=entry.created_at or _now_iso(),
        )
        episodes.append(
            {
                "episode_number": saved.episode_number,
                "run_id": saved.run_id,
                "title": saved.title,
                "premise": saved.premise,
                "summary": saved.summary,
                "ending_state": saved.ending_state,
                "cliffhanger": saved.cliffhanger,
                "characters_seen": saved.characters_seen,
                "series_id": saved.series_id,
                "created_at": saved.created_at,
            }
        )
        _atomic_write_yaml(path, {"episodes": episodes})
        if (
            bible.story_mode in ("standalone", "limited_series")
            and bible.planned_episodes is not None
            and saved.episode_number >= bible.planned_episodes
        ):
            self.set_universe_status(universe_id, "completed")
        return saved

    def get_recent_sequel_context(
        self,
        universe_id: str,
        *,
        limit: int = 3,
        series_id: str | None = None,
    ) -> str:
        bible = self.load_bible(universe_id)
        entries = self.read_episode_log(universe_id, series_id=series_id)
        next_ep = (max((e.episode_number for e in entries), default=0)) + 1
        recent = entries[-max(1, int(limit)) :] if entries else []
        lines: list[str] = []
        if recent:
            for ep in recent:
                parts = [f"Episode {ep.episode_number}: {ep.title}"]
                if ep.summary:
                    parts.append(ep.summary)
                if ep.ending_state:
                    parts.append(f"Ending state: {ep.ending_state}")
                if ep.cliffhanger:
                    parts.append(f"Cliffhanger: {ep.cliffhanger}")
                if ep.characters_seen:
                    parts.append(f"Cast seen: {', '.join(ep.characters_seen)}")
                lines.append("- " + " — ".join(parts))

        if bible.story_mode == "standalone":
            directive = (
                "COMPLETE STANDALONE FILM — resolve the entire story with a definitive ending. "
                "No cliffhanger or sequel hook."
            )
        elif bible.story_mode == "limited_series":
            total = int(bible.planned_episodes or 2)
            if next_ep >= total:
                directive = (
                    f"FINAL PART ({next_ep} of {total}) — resolve every open thread with a definitive finale. "
                    "No cliffhanger."
                )
            else:
                directive = (
                    f"Part {next_ep} of {total} — advance the main arc and end on tension/handoff "
                    f"into Part {next_ep + 1}."
                )
        else:
            directive = "Ongoing episodic series — continue prior threads naturally."

        lines.append(f"Story Format Directive: {directive}")
        return "\n".join(lines)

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
            ambient_sfx=str(data.get("ambient_sfx") or ""),
            geography_notes=str(data.get("geography_notes") or ""),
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

    def list_universes(self, *, channel: str | None = None) -> list[str]:
        if not self.root.is_dir():
            return []
        want = _normalize_owner_channel(channel)
        out: list[str] = []
        for d in sorted(self.root.iterdir()):
            if not d.is_dir() or d.name.startswith("_"):
                continue
            if want is not None:
                try:
                    owner = self.load_bible(d.name).owner_channel
                except FileNotFoundError:
                    continue
                if owner != want:
                    continue
            out.append(d.name)
        return out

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
