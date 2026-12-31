from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class OutfitPreset:
    id: str
    description: str = ""


@dataclass
class CharacterSheet:
    id: str
    display_name: str
    immutable_traits: str = ""
    speaker_wav: str | None = None
    voice_profile: str = ""
    voice_engine: str = "qwen3_tts"
    voice_preset: str | None = None
    reference_images: list[str] = field(default_factory=list)
    outfits: dict[str, OutfitPreset] = field(default_factory=dict)
    # Phase M10: backward-compatible lifecycle, authority & model approval fields
    role: str = "recurring"  # lead | recurring | guest | cameo
    cast_status: str = "active"  # active | dormant | departed | deceased | flashback_only
    authority: str = "creator"  # creator | ai_auto
    pinned: bool = False
    canon_approval_status: str = "pending"  # pending | approved | rejected
    canon_approval_note: str = ""
    introduced_in: str | None = None
    last_seen_in: str | None = None
    departed_in: str | None = None
    personality_notes: str = ""
    relationships: dict[str, str] = field(default_factory=dict)


@dataclass
class LocationSheet:
    id: str
    display_name: str
    environment_traits: str = ""
    lighting_default: str = ""
    time_of_day_variants: dict[str, str] = field(default_factory=dict)
    reference_images: list[str] = field(default_factory=list)


@dataclass
class PlotMandate:
    id: str
    summary: str
    scope: str = "next_episode"  # next_episode | series_arc | universe
    status: str = "active"  # active | fulfilled | archived
    authority: str = "creator"  # creator | ai_auto
    episode_ref: str | None = None
    created_at: str = ""


@dataclass
class UniverseBible:
    id: str
    display_name: str
    schema_version: str = "1"
    default_aspect_ratio: str = "16:9"
    style_prefix: str = ""
    narrator_speaker_wav: str | None = None
    default_music_path: str | None = None
    auto_cast_policy: str = "confirm_all"  # confirm_all | auto_minor_only | auto_all


@dataclass
class SeriesArc:
    id: str
    universe_id: str
    display_name: str
    inherits_canon: bool = True
    tone_shift: str = ""
