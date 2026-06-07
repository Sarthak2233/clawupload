import os
import random

import requests

from core.config import get_prompts_config
from core.constants import API_URL
from core.logger import get_logger
from utils.retry import retry

logger = get_logger(__name__)

OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")
MAX_TOKENS_INPUT = 150_000

# Fallbacks used if prompts.yaml can't be loaded
_FALLBACK_SYSTEM = (
    "You are a viral YouTube Shorts script writer. "
    "Create engaging, punchy content based on provided real-time data."
)
_FALLBACK_USER_TEMPLATE = (
    "{context}\n"
    "Create a viral YouTube Shorts script about: {topic}\n"
    "Requirements:\n"
    "- Hook in first 3 seconds\n"
    "- 30-45 seconds duration when read\n"
    "- 3-5 short sentences\n"
    "- Call to action at end\n"
    "- Incorporate key facts from the news data above\n"
    "- Format: Just the spoken words, no scene descriptions\n\n"
    "Output only the script text, nothing else."
)


def _get_prompt() -> tuple[str, str]:
    """Load system + user_template from prompts.yaml; fall back to hardcoded strings."""
    try:
        cfg = get_prompts_config().get("script_short", {})
        system = cfg.get("system", "").strip()
        user_tmpl = cfg.get("user_template", "").strip()
        if system and user_tmpl:
            return system, user_tmpl
    except Exception as exc:
        logger.warning("Could not load prompts.yaml — using fallbacks: %s", exc)
    return _FALLBACK_SYSTEM, _FALLBACK_USER_TEMPLATE


@retry(max_attempts=3, delay=5.0)
def _call_script_api(topic: str, context: str) -> str | None:
    system_prompt, user_template = _get_prompt()          # ← load from YAML
    payload = {
        "model": "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free",
        "max_tokens": 1200,
        "messages": [
            {"role": "system", "content": system_prompt},
            {
                "role": "user",
                "content": user_template.format(context=context, topic=topic),
            },
        ],
    }
    response = requests.post(
        url=API_URL,
        headers={
            "Authorization": f"Bearer {OPENROUTER_API_KEY}",
            "Content-Type": "application/json",
        },
        json=payload,
        timeout=60,
    )
    data = response.json()
    if "choices" in data:
        return data["choices"][0]["message"]["content"].strip()
    logger.error("Script API unexpected response: %s", data)
    return None


def generate_script(topic: str, article_context: dict | None = None) -> str | None:
    """Generate a 30-45 second YouTube Shorts script via OpenRouter."""
    context = _build_context(topic, article_context)
    try:
        raw_script = _call_script_api(topic, context)
        if not raw_script:
            return None
            
        # Clean LLM fluff (removes instructions or conversational filler)
        cleaned = _clean_llm_script(raw_script)
        
        # Safety cap: If it's still way too long for a Short (e.g. > 2000 chars), truncate
        if len(cleaned) > 1500:
            logger.warning("Script too long (%d chars), truncating for safety.", len(cleaned))
            cleaned = cleaned[:1500] + "..."
            
        return cleaned
    except Exception as exc:
        logger.error("Script generation failed for topic '%s': %s", topic, exc)
        return None


def _clean_llm_script(text: str) -> str:
    """Remove instructions, prefixes, and formatting often added by LLMs."""
    # Remove common prefixes
    prefixes = [
        "Here is a viral YouTube Shorts script",
        "Here is the script",
        "Script:",
        "Spoken words only:",
        "YouTube Shorts Script:",
    ]
    
    lines = text.split("\n")
    processed_lines = []
    
    for line in lines:
        line = line.strip()
        if not line:
            continue
            
        # Skip lines that look like instructions or metadata
        if any(line.lower().startswith(p.lower()) for p in ["requirements:", "hook:", "duration:", "sentences:", "format:"]):
            continue
        if any(line.lower().endswith(p.lower()) for p in ["seconds", "short sentences", "nothing else"]):
            if "script" in line.lower() or "produce" in line.lower():
                continue
                
        # Remove markdown bolding/italics
        line = line.replace("**", "").replace("__", "").replace("*", "")
        
        processed_lines.append(line)
        
    return " ".join(processed_lines)


@retry(max_attempts=3, delay=5.0)
def _call_long_script_api(topic: str, num_scenes: int) -> str | None:
    try:
        cfg = get_prompts_config().get("script_long", {})
        system = cfg.get("system", "").strip() or _FALLBACK_SYSTEM
        user_tmpl = cfg.get("user_template", "").strip()
    except Exception as exc:
        logger.warning("Could not load script_long prompt — using fallback: %s", exc)
        system = _FALLBACK_SYSTEM
        user_tmpl = (
            "Write a full 3-5 minute YouTube video script about: {topic}\n"
            "Structure into {num_scenes} scenes.\n"
            "Output only spoken words, no stage directions."
        )

    payload = {
        "model": os.getenv("OPENROUTER_SCRIPT_MODEL", "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free"),
        "max_tokens": 4000,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user_tmpl.format(topic=topic, num_scenes=num_scenes)},
        ],
    }
    response = requests.post(
        url=API_URL,
        headers={
            "Authorization": f"Bearer {OPENROUTER_API_KEY}",
            "Content-Type": "application/json",
        },
        json=payload,
        timeout=120,
    )
    data = response.json()
    if "choices" in data:
        return data["choices"][0]["message"]["content"].strip()
    logger.error("Long script API unexpected response: %s", data)
    return None


def write_long_script(topic: str, num_scenes: int = 22) -> str | None:
    """Generate a long-form YouTube script via OpenRouter."""
    try:
        return _call_long_script_api(topic, num_scenes)
    except Exception as exc:
        logger.error("Long script generation failed for '%s': %s", topic, exc)
        return None


# ─────────────────────────────────────────────────────────────────────────────
# TOPIC GENERATOR
# ─────────────────────────────────────────────────────────────────────────────


@retry(max_attempts=3, delay=5.0)
def _call_topic_generator_api(
    domain: str,
    count: int,
    duration_minutes: int,
) -> list[str]:
    """Call OpenRouter to generate topic ideas using topic_generator prompt."""
    try:
        cfg = get_prompts_config().get("topic_generator", {})
        system = cfg.get("system", "").strip()
        user_tmpl = cfg.get("user_template", "").strip()
    except Exception as exc:
        logger.warning("Could not load topic_generator prompt: %s", exc)
        system = "You are a YouTube content strategist. Generate unique, trending, high-engagement video topics."
        user_tmpl = (
            'Generate {count} unique YouTube video topic ideas for the "{domain}" niche.\n'
            "Each topic should be specific, factual, and suitable for a {duration}-minute video.\n"
            "Return only a numbered list of topics, nothing else."
        )
    
    if not system:
        system = "You are a YouTube content strategist. Generate unique video topics."
    if not user_tmpl:
        user_tmpl = (
            'Generate {count} unique YouTube video topic ideas for the "{domain}" niche.\n'
            "Return only a numbered list of topics."
        )
    
    payload = {
        "model": os.getenv("OPENROUTER_SCRIPT_MODEL", "nvidia/nemotron-3-super-120b-a12b:free"),
        "max_tokens": 1500,
        "messages": [
            {"role": "system", "content": system},
            {
                "role": "user",
                "content": user_tmpl.format(
                    count=count,
                    domain=domain,
                    duration=duration_minutes,
                ),
            },
        ],
    }
    
    response = requests.post(
        url=API_URL,
        headers={
            "Authorization": f"Bearer {OPENROUTER_API_KEY}",
            "Content-Type": "application/json",
        },
        json=payload,
        timeout=60,
    )
    data = response.json()
    
    if "choices" not in data:
        logger.error("Topic generator API unexpected response: %s", data)
        return []
    
    raw_text = data["choices"][0]["message"]["content"].strip()
    return _parse_topic_list(raw_text)


def _parse_topic_list(raw_text: str) -> list[str]:
    """Parse numbered list of topics from LLM response."""
    topics = []
    for line in raw_text.split("\n"):
        line = line.strip()
        if not line:
            continue
        cleaned = line.lstrip("0123456789.)-: ").strip()
        if cleaned and len(cleaned) > 10:
            topics.append(cleaned)
    return topics


def generate_topics(
    domain: str,
    count: int = 5,
    duration_minutes: int = 5,
) -> list[str]:
    """
    Generate topic ideas for a given domain/niche using the topic_generator prompt.
    
    Args:
        domain: The niche/domain for topic ideation (e.g., 'philosophy', 'simulation').
        count: Number of topics to generate.
        duration_minutes: Target video duration for the topics.
    
    Returns:
        List of topic strings.
    """
    try:
        topics = _call_topic_generator_api(domain, count, duration_minutes)
        logger.info("Generated %d topics for domain '%s'", len(topics), domain)
        return topics
    except Exception as exc:
        logger.error("Topic generation failed for domain '%s': %s", domain, exc)
        return []


def select_topic(
    topics: list[str],
    strategy: str = "first",
) -> str | None:
    """
    Select a topic from the generated list based on strategy.
    
    Args:
        topics: List of generated topics.
        strategy: Selection strategy - 'first', 'random', or 'ranked'.
    
    Returns:
        Selected topic string, or None if list is empty.
    """
    if not topics:
        return None
    
    if strategy == "random":
        return random.choice(topics)
    elif strategy == "ranked":
        return topics[0]
    else:
        return topics[0]


def _build_context(topic: str, article_context: dict | None) -> str:
    if article_context:
        ctx = (
            "Based on this selected trending article:\n"
            f"- Title: {article_context.get('title', '')}\n"
            f"- Summary: {article_context.get('summary', '')}\n"
            f"- Published: {article_context.get('published_at', '')}\n"
            f"- Topic domain: {article_context.get('domain', '')}\n"
        )
    else:
        ctx = f"General topic: {topic}\n"

    if len(ctx) > MAX_TOKENS_INPUT:
        ctx = ctx[:MAX_TOKENS_INPUT]
    return ctx
