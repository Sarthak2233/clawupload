import os

import requests

from core.constants import API_URL, MUSIC_BASE_DIR
from core.logger import get_logger
from utils.retry import retry
from collections import defaultdict
import re


logger = get_logger(__name__)

def _get_openrouter_api_key() -> str:
    return os.getenv("OPENROUTER_API_KEY", "").strip()


MOOD_KEYWORDS = {
    "upbeat": [
        "breakthrough", "exciting", "future", "success", "innovative", "celebrate",
        "achievement", "win", "growth", "opportunity", "victory", "trending",
        "optimistic", "amazing", "positive", "inspiring", "bright", "joyful", "record", "headline",
    ],
    "somber": [
        "crisis", "challenge", "warning", "sad", "difficult", "struggle", "loss",
        "tragedy", "disaster", "failure", "hardship", "alert", "concern", "risk", "danger",
        "unfortunate", "shock", "fear", "urgent", "problem",
    ],
    "techy": [
        "AI", "technology", "robot", "cyber", "data", "computing", "digital",
        "machine learning", "algorithm", "innovation", "programming", "software",
        "hardware", "network", "automation", "IoT", "blockchain", "cloud", "analytics", "VR",
    ],
    "space": [
        "space", "universe", "galaxy", "nasa", "planet", "exploration",
        "astronomy", "cosmos", "rocket", "asteroid", "mission", "orbit",
        "stars", "black hole", "milky way", "telescope", "astronaut", "gravity",
        "extraterrestrial", "satellite",
    ],
    "health": [
        "health", "wellness", "cure", "body", "mind", "medical",
        "fitness", "nutrition", "mental", "disease", "therapy", "exercise",
        "prevention", "doctor", "hospital", "treatment", "vaccine", "recovery", "care", "selfcare",
    ],
    "finance": [
        "crypto", "stock", "market", "economy", "money", "invest",
        "trading", "portfolio", "financial", "bitcoin", "investment", "fund",
        "profit", "loss", "budget", "growth", "banking", "shares", "funding", "revenue",
    ],
    "funny": [
        "funny", "hilarious", "joke", "meme", "laugh", "humor", "comic", "viral",
        "entertainment", "prank",
    ],
    "dramatic": [
        "shock", "dramatic", "intense", "crisis", "unexpected", "twist", "reveal",
        "emotional", "tension", "climax",
    ],
    "inspirational": [
        "motivation", "inspire", "hero", "dream", "courage", "success", "goal",
        "vision", "empower", "leadership",
    ],
    "philosophy": [
        "philosophy", "consciousness", "existence", "reality", "thought", "mind",
        "existential", "wisdom", "knowledge", "truth", "meaning", "perception",
        "theory", "reasoning", "contemplation", "question",
    ],
    "simulation": [
        "simulation", "virtual", "matrix", "digital", "artificial", "reality",
        "universe", "nature of reality", "simulated", "hypothesis", "program",
        "code", "computational", "illusion",
    ],
    "science_mysteries": [
        "mystery", "unexplained", "phenomenon", "mystery", "science", "unknown",
        "quantum", "anomaly", "cosmic", "secret", "discovery", "puzzle",
        "paradox", "unsolved", "enigma", "weird", "strange",
    ],
    "ancient_wisdom": [
        "ancient", "wisdom", "history", "civilization", "lost", "knowledge",
        "past", "historical", "archaeology", "secret", "legacy", "tradition",
        "cultural", "heritage", "ancestors", "forgotten",
    ],
    "general": [
        "news", "update", "trend", "breaking", "today", "latest", "viral",
        "information", "report", "story", "headline", "event", "hot", "alert", "announcement",
    ],
}


@retry(max_attempts=2, delay=3.0)
def _classify_with_ai(script: str) -> str | None:
    moods = ", ".join(MOOD_KEYWORDS.keys())
    response = requests.post(
        url=API_URL,
        headers={
            "Authorization": f"Bearer {_get_openrouter_api_key()}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://clawupload.local",
            "X-Title": "ClawUpload Mood Classifier",
        },
        json={
            "model": "nvidia/nemotron-3-super-120b-a12b:free",
            "messages": [
                {
                    "role": "system",
                    "content": (
                        f"Analyze the following YouTube Shorts script and suggest a single "
                        f"suitable music mood from these options: {moods}. "
                        "Respond with only the mood word, nothing else."
                    ),
                },
                {"role": "user", "content": script},
            ],
        },
        timeout=20,
    )
    data = response.json()
    if "choices" in data:
        ai_mood = data["choices"][0]["message"]["content"].strip().lower()
        if ai_mood in MOOD_KEYWORDS:
            return ai_mood
    return None


def classify_script_mood(script: str) -> str:
    """
    Score-based mood classification.
    Returns the mood with the highest score.
    """

    script_lower = script.lower()
    scores: dict[str, float] = defaultdict(float)

    # Normalize text
    words = re.findall(r"\b\w+\b", script_lower)

    for mood, keywords in MOOD_KEYWORDS.items():
        if mood == "general":
            continue

        mood_score = 0

        for keyword in keywords:
            keyword_lower = keyword.lower()

            # Multi-word phrase
            if " " in keyword_lower:
                count = script_lower.count(keyword_lower)
                mood_score += count * 3  # phrases get extra weight

            # Single word
            else:
                count = words.count(keyword_lower)
                mood_score += count

        scores[mood] = mood_score

    # No matches found
    if not scores or max(scores.values()) == 0:
        try:
            ai_mood = _classify_with_ai(script)
            if ai_mood:
                return ai_mood
        except Exception as exc:
            logger.warning("AI mood classification failed: %s", exc)

        return "general"

    return max(scores, key=lambda k: scores[k])


def get_music_path(mood: str) -> str | None:
    """
    Return an absolute path to the music base directory for the given mood,
    rooted at MUSIC_BASE_DIR.
    """
    import random

    mood_dir = os.path.join(MUSIC_BASE_DIR, mood)
    if os.path.isdir(mood_dir):
        files = [f for f in os.listdir(mood_dir) if f.lower().endswith(".mp3")]
        if files:
            return os.path.join(mood_dir, random.choice(files))

    # Fallback to general
    general_dir = os.path.join(MUSIC_BASE_DIR, "general")
    if os.path.isdir(general_dir):
        files = [f for f in os.listdir(general_dir) if f.lower().endswith(".mp3")]
        if files:
            return os.path.join(general_dir, random.choice(files))

    return None
