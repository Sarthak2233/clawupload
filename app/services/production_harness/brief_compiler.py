from __future__ import annotations

import re
from dataclasses import dataclass, field


@dataclass
class CreativeBrief:
    """Natural-language creative intention from the operator."""

    text: str
    universe_id: str | None = None
    profile: str | None = None


@dataclass
class ProductionSpec:
    """Structured production intent consumed by movie_pipeline."""

    premise: str
    duration_seconds: float
    profile: str
    mood_keywords: list[str] = field(default_factory=list)
    aesthetic_keywords: list[str] = field(default_factory=list)
    raw_brief: str = ""


_DURATION_RE = re.compile(
    r"(?P<num>\d+(?:\.\d+)?)\s*[-–]?\s*(?P<unit>min(?:ute)?s?|m|sec(?:ond)?s?|s)\b",
    re.IGNORECASE,
)
_PROFILE_HINTS = (
    ("vertical", "movie_9x16"),
    ("9:16", "movie_9x16"),
    ("shorts", "movie_9x16"),
    ("16:9", "movie_16x9"),
    ("episodic", "movie_16x9"),
    ("youtube", "movie_16x9"),
)


def _parse_duration_seconds(text: str, *, profile: str) -> float | None:
    for match in _DURATION_RE.finditer(text):
        num = float(match.group("num"))
        unit = match.group("unit").lower()
        if unit.startswith("min") or unit == "m":
            return num * 60.0
        return num
    return None


def _default_duration_for_profile(profile: str) -> float:
    if profile == "movie_9x16":
        return 210.0
    return 660.0


def _infer_profile(text: str, explicit: str | None) -> str:
    if explicit in ("movie_16x9", "movie_9x16"):
        return explicit
    lower = text.lower()
    for hint, prof in _PROFILE_HINTS:
        if hint in lower:
            return prof
    return "movie_16x9"


def _extract_keywords(text: str, labels: tuple[str, ...]) -> list[str]:
    found: list[str] = []
    lower = text.lower()
    for label in labels:
        if label in lower:
            found.append(label)
    return found


def compile_creative_brief(brief: CreativeBrief) -> ProductionSpec:
    """Compile NL brief into ProductionSpec (no LLM — heuristic extractor)."""
    text = (brief.text or "").strip()
    if not text:
        raise ValueError("Creative brief text is empty")
    profile = _infer_profile(text, brief.profile)
    duration = _parse_duration_seconds(text, profile=profile)
    if duration is None:
        duration = _default_duration_for_profile(profile)
    mood = _extract_keywords(
        text,
        (
            "emotional",
            "dramatic",
            "hopeful",
            "mysterious",
            "documentary",
            "cinematic",
            "atmospheric",
            "tense",
            "uplifting",
        ),
    )
    aesthetic = _extract_keywords(
        text,
        (
            "photorealistic",
            "underwater",
            "noir",
            "sci-fi",
            "fantasy",
            "polished",
            "gritty",
            "neon",
        ),
    )
    premise = text
    if len(premise) > 1200:
        premise = premise[:1200].rsplit(" ", 1)[0] + "…"
    return ProductionSpec(
        premise=premise,
        duration_seconds=duration,
        profile=profile,
        mood_keywords=mood,
        aesthetic_keywords=aesthetic,
        raw_brief=text,
    )