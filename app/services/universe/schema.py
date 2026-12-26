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
    reference_images: list[str] = field(default_factory=list)
    outfits: dict[str, OutfitPreset] = field(default_factory=dict)


@dataclass
class UniverseBible:
    id: str
    display_name: str
    schema_version: str = "1"
    default_aspect_ratio: str = "16:9"
    style_prefix: str = ""
    narrator_speaker_wav: str | None = None
    default_music_path: str | None = None


@dataclass
class SeriesArc:
    id: str
    universe_id: str
    display_name: str
    inherits_canon: bool = True
    tone_shift: str = ""