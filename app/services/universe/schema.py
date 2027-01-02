from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class OutfitPreset:
    id: str
    description: str = ""


@dataclass
class VisualLookBible:
    color_palette: dict[str, str] = field(default_factory=dict)
    grade_lut: str = ""
    lens_kit: list[str] = field(default_factory=list)
    lighting_philosophy: str = ""
    contrast_key: str = ""
    film_texture: str = ""
    negative_prompt: str = ""
    theme_tone: str = ""


@dataclass
class SoundBible:
    music_arc: dict[str, str] = field(default_factory=dict)
    default_ambient_db: float = -24.0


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
    # Cinematography / continuity extensions (optional, backward-compatible)
    physical_profile: str = ""
    signature_props: list[str] = field(default_factory=list)
    default_body_language: str = ""


@dataclass
class LocationSheet:
    id: str
    display_name: str
    environment_traits: str = ""
    lighting_default: str = ""
    time_of_day_variants: dict[str, str] = field(default_factory=dict)
    reference_images: list[str] = field(default_factory=list)
    ambient_sfx: str = ""
    geography_notes: str = ""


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
class EpisodeLogEntry:
    episode_number: int
    run_id: str
    title: str
    premise: str = ""
    summary: str = ""
    ending_state: str = ""
    cliffhanger: str = ""
    characters_seen: list[str] = field(default_factory=list)
    series_id: str | None = None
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
    owner_channel: str | None = None
    story_mode: str = "episodic"  # standalone | limited_series | episodic
    planned_episodes: int | None = None
    universe_status: str = "active"  # active | completed | archived
    visual_look: VisualLookBible = field(default_factory=VisualLookBible)
    sound_bible: SoundBible = field(default_factory=SoundBible)


@dataclass
class SeriesArc:
    id: str
    universe_id: str
    display_name: str
    inherits_canon: bool = True
    tone_shift: str = ""
