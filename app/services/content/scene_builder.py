"""Split long-form scripts into timed scenes for hybrid image/video composition."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal, cast

from core.config import get_prompts_config
from core.logger import get_logger

logger = get_logger(__name__)

MediaType = Literal["image", "video"]
Emotion = Literal["calm", "intense", "mysterious", "reflective", "neutral"]
Pace = Literal["slow", "medium", "fast"]


@dataclass
class Scene:
    index: int
    text: str
    visual_prompt: str
    duration: float
    audio_start: float = 0.0
    media_type: MediaType = "image"
    emotion: Emotion = "neutral"
    pace: Pace = "medium"
    pause_ms: int = 0
    aspect_ratio: str = "16:9"


# ─────────────────────────────────────────────────────────────────────────────
# EMOTION/PACE DETECTION
# ─────────────────────────────────────────────────────────────────────────────

EMOTION_KEYWORDS = {
    "intense": [
        "shocking", "explosive", "terrifying", "devastating", "urgent",
        "crisis", "danger", "breaking", "critical", "alarming", "dramatic",
        "powerful", "overwhelming", "extreme", "violent",
    ],
    "mysterious": [
        "mystery", "unknown", "secret", "hidden", "enigma", "puzzle",
        "unexplained", "strange", "bizarre", "curious", "wonder", "ancient",
        "forbidden", "dark", "shadow", "cryptic",
    ],
    "reflective": [
        "meaning", "purpose", "life", "death", "existence", "consciousness",
        "soul", "philosophy", "wisdom", "truth", "reality", "perception",
        "think", "consider", "ponder", "reflect", "contemplate",
    ],
    "calm": [
        "peaceful", "serene", "gentle", "quiet", "soft", "tranquil",
        "harmony", "balance", "nature", "flow", "ease", "stillness",
    ],
}

PACE_KEYWORDS = {
    "fast": [
        "quickly", "rapidly", "suddenly", "instantly", "immediately",
        "breaking", "urgent", "now", "fast", "speed", "rush",
    ],
    "slow": [
        "slowly", "gradually", "over time", "centuries", "millennia",
        "ancient", "eternal", "forever", "timeless", "ages",
    ],
}


def _detect_emotion(text: str) -> Emotion:
    """Detect scene emotion from text keywords."""
    text_lower = text.lower()
    scores: dict[str, int] = {}
    
    for emotion, keywords in EMOTION_KEYWORDS.items():
        scores[emotion] = sum(1 for kw in keywords if kw in text_lower)
    
    if not any(scores.values()):
        return "neutral"
    
    best_emotion = max(scores, key=lambda k: scores[k])
    return cast(Emotion, best_emotion if scores[best_emotion] > 0 else "neutral")


def _detect_pace(text: str) -> Pace:
    """Detect scene pace from text keywords."""
    text_lower = text.lower()
    fast_score = sum(1 for kw in PACE_KEYWORDS["fast"] if kw in text_lower)
    slow_score = sum(1 for kw in PACE_KEYWORDS["slow"] if kw in text_lower)
    
    if fast_score > slow_score:
        return "fast"
    elif slow_score > fast_score:
        return "slow"
    return "medium"


def _calculate_pause_ms(emotion: Emotion, pace: Pace, is_scene_end: bool) -> int:
    """Calculate pause duration after scene narration."""
    base_pause = 300
    
    emotion_modifier = {
        "calm": 200,
        "reflective": 400,
        "mysterious": 300,
        "intense": -100,
        "neutral": 0,
    }
    
    pace_modifier = {
        "slow": 200,
        "medium": 0,
        "fast": -150,
    }
    
    pause = base_pause + emotion_modifier.get(emotion, 0) + pace_modifier.get(pace, 0)
    
    if is_scene_end:
        pause += 500
    
    return max(0, pause)


# ─────────────────────────────────────────────────────────────────────────────
# VISUAL PROMPT GENERATION (template-driven)
# ─────────────────────────────────────────────────────────────────────────────

_DEFAULT_VISUAL_PROMPT_TEMPLATE = (
    '{aspect_ratio} cinematic still that literally illustrates this narration: "{scene_text}". '
    "Style: {style}. Stay faithful to the described subject; no text overlays or watermarks."
)


def _get_visual_prompt_template() -> str:
    """Load visual prompt template from prompts.yaml, fallback to default."""
    try:
        cfg = get_prompts_config().get("scene_visual_prompt", {})
        template = cfg.get("template", "").strip()
        if template:
            return template
    except Exception as exc:
        logger.warning("Could not load scene_visual_prompt template: %s", exc)
    return _DEFAULT_VISUAL_PROMPT_TEMPLATE


def _extract_keywords(text: str, max_words: int = 12) -> str:
    """Extract meaningful keywords from scene text."""
    stop = {
        "the", "a", "an", "and", "or", "but", "in", "on", "at", "to", "for",
        "of", "with", "by", "from", "as", "is", "was", "are", "were", "be",
        "been", "being", "have", "has", "had", "do", "does", "did", "will",
        "would", "could", "should", "may", "might", "must", "shall", "can",
        "this", "that", "these", "those", "it", "its", "they", "them", "their",
    }
    words = re.findall(r"[A-Za-z0-9']+", text.lower())
    keywords = [w for w in words if w not in stop and len(w) > 2]
    if not keywords:
        return text[:120]
    return " ".join(keywords[:max_words])


def _generate_visual_prompt(
    text: str,
    style: str = "cinematic",
    emotion: Emotion = "neutral",
    aspect_ratio: str = "16:9",
) -> str:
    """Generate visual prompt using template from prompts.yaml."""
    template = _get_visual_prompt_template()
    # Prefer full narration (truncated) over aggressive keyword stripping
    cleaned = " ".join((text or "").split())
    scene_text = cleaned[:220] if cleaned else _extract_keywords(text)

    emotion_modifiers = {
        "calm": "serene, peaceful atmosphere",
        "intense": "dramatic, high contrast",
        "mysterious": "moody, shadowy, enigmatic",
        "reflective": "contemplative, philosophical",
        "neutral": "",
    }
    emotion_mod = emotion_modifiers.get(emotion, "")
    if emotion_mod:
        scene_text = f"{scene_text}, {emotion_mod}"

    try:
        return template.format(
            style=style,
            scene_text=scene_text,
            aspect_ratio=aspect_ratio,
        )
    except KeyError:
        return (
            f'{aspect_ratio} cinematic still that literally illustrates this narration: "{scene_text}". '
            f"Style: {style}. No text overlays or watermarks."
        )


# ─────────────────────────────────────────────────────────────────────────────
# SCENE BUILDING
# ─────────────────────────────────────────────────────────────────────────────


def _split_sentences(script: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+", script.strip())
    return [s.strip() for s in parts if s.strip()]


def _bucket_sentences(sentences: list[str], n: int) -> list[list[str]]:
    if not sentences:
        return [["Scene content unavailable."]] * n
    size = max(1, len(sentences) // n)
    buckets = [sentences[i : i + size] for i in range(0, len(sentences), size)]
    if len(buckets) > n:
        buckets = buckets[:n]
    while len(buckets) < n:
        buckets.append(buckets[-1] if buckets else sentences)
    return buckets


def _estimate_duration(text: str, min_duration: float = 6.0, pace: Pace = "medium") -> float:
    """Estimate scene duration based on word count and pace."""
    words = len(text.split())
    
    pace_wpm = {
        "slow": 2.0,
        "medium": 2.5,
        "fast": 3.0,
    }
    wpm = pace_wpm.get(pace, 2.5)
    
    return max(min_duration, words / wpm)


def _video_scene_indices(num_scenes: int, num_video: int) -> set[int]:
    """Evenly spaced indices marked as video clips."""
    if num_scenes <= 0 or num_video <= 0:
        return set()
    num_video = min(num_video, num_scenes)
    if num_video == num_scenes:
        return set(range(num_scenes))
    return {int(i * num_scenes / num_video) for i in range(num_video)}


def build_scenes(
    script: str,
    num_scenes: int,
    *,
    style: str = "cinematic",
    video_clip_ratio: float = 0.3,
    num_images: int | None = None,
    scene_duration_min: float = 6.0,
    aspect_ratio: str = "16:9",
) -> list[Scene]:
    """
    Split a script into scenes with emotion/pace metadata.

    When num_images is set, exactly that many scenes are images and the rest
    are silent model video clips. Otherwise video_clip_ratio spaces video scenes.
    aspect_ratio should be e.g. "16:9 widescreen (cinematic)" or "9:16 (vertical)".
    """
    sentences = _split_sentences(script)
    buckets = _bucket_sentences(sentences, num_scenes)

    if num_images is not None:
        num_images = max(0, min(int(num_images), num_scenes))
        video_indices = _video_scene_indices(num_scenes, num_scenes - num_images)
    else:
        video_every = max(1, int(round(1 / video_clip_ratio))) if video_clip_ratio > 0 else 0
        video_indices = (
            {i for i in range(num_scenes) if video_every and (i % video_every == 0)}
            if video_every
            else set()
        )

    scenes: list[Scene] = []
    cumulative = 0.0

    for i, bucket in enumerate(buckets):
        text = " ".join(bucket)

        emotion = _detect_emotion(text)
        pace = _detect_pace(text)

        is_last_scene = i == len(buckets) - 1
        pause_ms = _calculate_pause_ms(emotion, pace, is_scene_end=is_last_scene)

        visual_prompt = _generate_visual_prompt(
            text, style=style, emotion=emotion, aspect_ratio=aspect_ratio
        )
        duration = _estimate_duration(text, min_duration=scene_duration_min, pace=pace)
        media_type: MediaType = "video" if i in video_indices else "image"

        scenes.append(
            Scene(
                index=i,
                text=text,
                visual_prompt=visual_prompt,
                duration=duration,
                audio_start=cumulative,
                media_type=media_type,
                emotion=emotion,
                pace=pace,
                pause_ms=pause_ms,
                aspect_ratio=aspect_ratio,
            )
        )
        cumulative += duration

    emotion_counts: dict[str, int] = {}
    pace_counts: dict[str, int] = {}
    for s in scenes:
        emotion_counts[s.emotion] = emotion_counts.get(s.emotion, 0) + 1
        pace_counts[s.pace] = pace_counts.get(s.pace, 0) + 1

    logger.info(
        "Built %d scenes (%d image / %d video) | emotions: %s | paces: %s",
        len(scenes),
        sum(1 for s in scenes if s.media_type == "image"),
        sum(1 for s in scenes if s.media_type == "video"),
        emotion_counts,
        pace_counts,
    )

    return scenes
