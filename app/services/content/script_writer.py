import os
import random
import time

import requests

from core.config import get_prompts_config, resolve_model_setting
from core.constants import API_URL
from core.logger import get_logger
from services.observability.run_trace import emit_model_io, emit_route_decision
from utils.retry import retry

logger = get_logger(__name__)

def _get_openrouter_api_key() -> str:
    return os.getenv("OPENROUTER_API_KEY", "").strip()


MAX_TOKENS_INPUT = 150_000

_FALLBACK_SHORT_IDEA_SYSTEM = (
    "You are a viral YouTube Shorts narrator. "
    "Output continuous spoken narration only — no markdown, titles, bullets, or stage directions. "
    "Cold-open with a hook, keep pacing tight, end with a brief follow CTA."
)
_FALLBACK_SHORT_IDEA_USER = (
    "Channel / Niche: {channel_niche}\n"
    "Topic: {topic}\n"
    "Max spoken duration: {max_seconds} seconds (~{max_words} words).\n\n"
    "Write the narration. Spoken words only."
)

_FALLBACK_LONG_SYSTEM = (
    "You are a documentary voice-over writer for 3–5 minute YouTube videos. "
    "Output spoken narration only — no titles, scene labels, or markdown. "
    "Hook, context, escalating stakes, memorable close; every paragraph adds new information."
)
_FALLBACK_LONG_USER = (
    "Topic: {topic}\n\n"
    "Write a complete documentary-style narration (~3–5 minutes) with about {num_scenes} "
    "natural unmarked beats. Hook → context → development → implications → light CTA. "
    "Spoken narration only."
)


def _get_short_idea_prompt() -> tuple[str, str]:
    """Load system + user_template for idea-driven Shorts scripts."""
    try:
        cfg = get_prompts_config().get("script_short_idea", {})
        system = cfg.get("system", "").strip()
        user_tmpl = cfg.get("user_template", "").strip()
        if system and user_tmpl:
            return system, user_tmpl
    except Exception as exc:
        logger.warning("Could not load script_short_idea from prompts.yaml: %s", exc)
    return _FALLBACK_SHORT_IDEA_SYSTEM, _FALLBACK_SHORT_IDEA_USER


def write_short_script(
    topic: str,
    channel_niche: str = "general",
    *,
    max_seconds: int = 60,
    prompt_override: str | None = None,
) -> str | None:
    """Generate a Shorts narration targeting max_seconds spoken (~2.3 words/sec)."""
    max_words = max(40, int(max_seconds * 2.3))
    system_prompt, user_template = _get_short_idea_prompt()
    user_content = user_template.format(
        topic=topic,
        channel_niche=channel_niche,
        max_seconds=max_seconds,
        max_words=max_words,
    )
    if prompt_override:
        user_content += f"\n\nAdditional Instructions: {prompt_override}"

    try:
        from services.compute_hub.llm_hook import try_hub_llm

        hub_raw = try_hub_llm(system_prompt, user_content, task_label="script_short", max_tokens=1200)
        if hub_raw:
            cleaned = _clean_llm_script(hub_raw)
            return cleaned[:1500] + "..." if len(cleaned) > 1500 else cleaned
    except Exception as exc:
        logger.debug("Colab Hub short script skipped: %s", exc)

    model_id = resolve_model_setting(
        "OPENROUTER_SCRIPT_MODEL",
        "cinema.script_model",
        "script_model",
        "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free",
    )
    payload = {
        "model": model_id,
        "max_tokens": 1200,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_content},
        ],
    }
    emit_route_decision(
        task_type="llm_batch",
        scene_index=None,
        chosen_backend="openrouter",
        reason="script_short",
        extra={"model": model_id},
    )
    t0 = time.monotonic()
    try:
        response = requests.post(
            url=API_URL,
            headers={
                "Authorization": f"Bearer {_get_openrouter_api_key()}",
                "Content-Type": "application/json",
            },
            json=payload,
            timeout=60,
        )
        data = response.json()
        usage = data.get("usage") if isinstance(data.get("usage"), dict) else {}
        if "choices" in data:
            raw_script = data["choices"][0]["message"]["content"].strip()
            cleaned = _clean_llm_script(raw_script)
            if len(cleaned) > 1500:
                logger.warning("Short idea script too long (%d chars), truncating.", len(cleaned))
                cleaned = cleaned[:1500] + "..."
            emit_model_io(
                provider="openrouter",
                model=model_id,
                prompt=user_content,
                params={"task_label": "script_short", "max_tokens": 1200},
                response_preview=cleaned,
                latency_ms=(time.monotonic() - t0) * 1000.0,
                tokens_in=usage.get("prompt_tokens"),
                tokens_out=usage.get("completion_tokens"),
                estimated_usd=usage.get("cost") if isinstance(usage.get("cost"), (int, float)) else 0.0,
                http_status=response.status_code,
                status="ok",
            )
            return cleaned
        emit_model_io(
            provider="openrouter",
            model=model_id,
            prompt=user_content,
            params={"task_label": "script_short"},
            response_preview=str(data)[:500],
            latency_ms=(time.monotonic() - t0) * 1000.0,
            http_status=response.status_code,
            status="error",
            error_category="unexpected_response",
        )
        logger.error("Short idea script API unexpected response: %s", data)
        return None
    except Exception as exc:
        emit_model_io(
            provider="openrouter",
            model=model_id,
            prompt=user_content,
            params={"task_label": "script_short"},
            response_preview=str(exc),
            latency_ms=(time.monotonic() - t0) * 1000.0,
            status="error",
            error_category=type(exc).__name__,
        )
        logger.error("Short idea script generation failed for topic '%s': %s", topic, exc)
        return None


def _clean_llm_script(text: str) -> str:
    """Remove instructions, prefixes, and formatting often added by LLMs."""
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

        if any(line.lower().startswith(p.lower()) for p in prefixes):
            continue
        if any(line.lower().startswith(p.lower()) for p in ["requirements:", "hook:", "duration:", "sentences:", "format:"]):
            continue
        if any(line.lower().endswith(p.lower()) for p in ["seconds", "short sentences", "nothing else"]):
            if "script" in line.lower() or "produce" in line.lower():
                continue

        line = line.replace("**", "").replace("__", "").replace("*", "")
        processed_lines.append(line)

    return " ".join(processed_lines)


@retry(max_attempts=3, delay=5.0)
def _call_long_script_api(topic: str, num_scenes: int, prompt_override: str | None = None) -> str | None:
    try:
        cfg = get_prompts_config().get("script_long", {})
        system = cfg.get("system", "").strip() or _FALLBACK_LONG_SYSTEM
        user_tmpl = cfg.get("user_template", "").strip() or _FALLBACK_LONG_USER
    except Exception as exc:
        logger.warning("Could not load script_long prompt — using fallback: %s", exc)
        system = _FALLBACK_LONG_SYSTEM
        user_tmpl = _FALLBACK_LONG_USER

    user_content = user_tmpl.format(topic=topic, num_scenes=num_scenes)
    if prompt_override:
        user_content += f"\n\nAdditional Instructions: {prompt_override}"

    try:
        from services.compute_hub.llm_hook import try_hub_llm

        hub_raw = try_hub_llm(system, user_content, task_label="script_long", max_tokens=4000)
        if hub_raw:
            return hub_raw
    except Exception as exc:
        logger.debug("Colab Hub long script skipped: %s", exc)

    model_id = resolve_model_setting(
        "OPENROUTER_SCRIPT_MODEL",
        "cinema.script_model",
        "script_model",
        "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free",
    )
    payload = {
        "model": model_id,
        "max_tokens": 4000,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user_content},
        ],
    }
    emit_route_decision(
        task_type="llm_batch",
        scene_index=None,
        chosen_backend="openrouter",
        reason="script_long",
        extra={"model": model_id},
    )
    t0 = time.monotonic()
    response = requests.post(
        url=API_URL,
        headers={
            "Authorization": f"Bearer {_get_openrouter_api_key()}",
            "Content-Type": "application/json",
        },
        json=payload,
        timeout=120,
    )
    data = response.json()
    usage = data.get("usage") if isinstance(data.get("usage"), dict) else {}
    if "choices" in data:
        text_out = data["choices"][0]["message"]["content"].strip()
        emit_model_io(
            provider="openrouter",
            model=model_id,
            prompt=user_content,
            params={"task_label": "script_long", "max_tokens": 4000},
            response_preview=text_out,
            latency_ms=(time.monotonic() - t0) * 1000.0,
            tokens_in=usage.get("prompt_tokens"),
            tokens_out=usage.get("completion_tokens"),
            estimated_usd=usage.get("cost") if isinstance(usage.get("cost"), (int, float)) else 0.0,
            http_status=response.status_code,
            status="ok",
        )
        return text_out
    emit_model_io(
        provider="openrouter",
        model=model_id,
        prompt=user_content,
        params={"task_label": "script_long"},
        response_preview=str(data)[:500],
        latency_ms=(time.monotonic() - t0) * 1000.0,
        http_status=response.status_code,
        status="error",
        error_category="unexpected_response",
    )
    logger.error("Long script API unexpected response: %s", data)
    return None


def write_long_script(topic: str, num_scenes: int = 22, prompt_override: str | None = None) -> str | None:
    """Generate a long-form YouTube script via OpenRouter."""
    try:
        return _call_long_script_api(topic, num_scenes, prompt_override)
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
        "model": resolve_model_setting(
            "OPENROUTER_SCRIPT_MODEL",
            "cinema.script_model",
            "script_model",
            "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free",
        ),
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
            "Authorization": f"Bearer {_get_openrouter_api_key()}",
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
    """Generate topic ideas for a given domain/niche using the topic_generator prompt."""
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
    """Select a topic from the generated list based on strategy."""
    if not topics:
        return None

    if strategy == "random":
        return random.choice(topics)
    elif strategy == "ranked":
        return topics[0]
    else:
        return topics[0]
