from __future__ import annotations

from pathlib import Path

import yaml

from core.logger import get_logger
from services.universe.schema import CharacterSheet, LocationSheet, SeriesArc, UniverseBible

logger = get_logger(__name__)

DEFAULT_ROOT = Path("universes")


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
        return UniverseBible(
            id=universe_id,
            display_name=data.get("display_name", universe_id),
            schema_version=str(data.get("schema_version", "1")),
            default_aspect_ratio=data.get("default_aspect_ratio", "16:9"),
            style_prefix=data.get("style_prefix", ""),
            narrator_speaker_wav=data.get("narrator_speaker_wav"),
            default_music_path=data.get("default_music_path"),
        )

    def load_character(self, universe_id: str, char_id: str) -> CharacterSheet:
        path = self.universe_path(universe_id) / "characters" / f"{char_id}.yaml"
        if not path.is_file():
            raise FileNotFoundError(f"character {char_id} in {universe_id}")
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        outfits = {
            k: {"id": k, "description": v if isinstance(v, str) else v.get("description", "")}
            for k, v in (data.get("outfits") or {}).items()
        }
        from services.universe.schema import OutfitPreset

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
        )

    def init_universe(
        self,
        universe_id: str,
        *,
        display_name: str | None = None,
        default_aspect_ratio: str = "16:9",
        style_prefix: str = "",
    ) -> Path:
        base = self.universe_path(universe_id)
        if (base / "universe.yaml").is_file():
            raise FileExistsError(universe_id)
        (base / "characters").mkdir(parents=True, exist_ok=True)
        (base / "spinoffs").mkdir(parents=True, exist_ok=True)
        payload = {
            "display_name": display_name or universe_id,
            "schema_version": "1",
            "default_aspect_ratio": default_aspect_ratio,
            "style_prefix": style_prefix or "",
        }
        (base / "universe.yaml").write_text(yaml.dump(payload, sort_keys=False), encoding="utf-8")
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
    ) -> Path:
        path = self.universe_path(universe_id) / "characters" / f"{char_id}.yaml"
        if path.is_file():
            raise FileExistsError(char_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        payload: dict[str, object] = {
            "display_name": display_name or char_id,
            "immutable_traits": immutable_traits or "",
            "voice_profile": voice_profile or "",
            "voice_engine": voice_engine or "qwen3_tts",
            "reference_images": [],
            "outfits": outfits or {"default": "casual look"},
        }
        if voice_preset:
            payload["voice_preset"] = voice_preset
        path.write_text(yaml.dump(payload, sort_keys=False), encoding="utf-8")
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
        path.write_text(yaml.dump(data, sort_keys=False), encoding="utf-8")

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
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "display_name": display_name or loc_id,
            "environment_traits": environment_traits or "",
            "lighting_default": lighting_default or "",
            "time_of_day_variants": time_of_day_variants or {},
            "reference_images": [],
        }
        path.write_text(yaml.dump(payload, sort_keys=False), encoding="utf-8")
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
        path.write_text(yaml.dump(data, sort_keys=False), encoding="utf-8")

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
        path.write_text(yaml.dump(data, sort_keys=False), encoding="utf-8")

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
        path.parent.mkdir(parents=True, exist_ok=True)
        payload: dict[str, object] = {
            "display_name": display_name or series_id,
            "inherits_canon": True,
        }
        if tone_shift:
            payload["tone_shift"] = tone_shift
        path.write_text(yaml.dump(payload, sort_keys=False), encoding="utf-8")
        return path

    def list_universes(self) -> list[str]:
        if not self.root.is_dir():
            return []
        return sorted(
            d.name for d in self.root.iterdir() if d.is_dir() and not d.name.startswith("_")
        )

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