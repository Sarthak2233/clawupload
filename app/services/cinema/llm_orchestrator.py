from __future__ import annotations

import json
import os
import re
import time

import requests

from core.config import get_prompts_config
from core.constants import API_URL
from core.logger import get_logger
from services.cinema.beat_sheet_schema import normalize_beat_sheet, validate_beat_sheet_payload
from services.cinema.duration_budgeter import DurationBudget
from services.observability.run_trace import emit_model_io, emit_route_decision
from services.universe.schema import UniverseBible

logger = get_logger(__name__)

def _get_openrouter_api_key() -> str:
    return os.getenv("OPENROUTER_API_KEY", "").strip()


_JSON_BLOCK_RE = re.compile(r"\{[\s\S]*\}", re.MULTILINE)


def _deterministic_beat_sheet(
    *,
    premise: str,
    budget: DurationBudget,
    universe_id: str,
    characters: list[str],
    outfits: dict[str, str],
    bible: UniverseBible,
    series_id: str | None = None,
    story_mode: str | None = None,
    episode_number: int | None = None,
    planned_episodes: int | None = None,
) -> dict:
    per_scene = max(1, int(budget.words_per_scene_ceiling))
    scenes = []
    for i in range(budget.scene_count):
        lead = characters[i % len(characters)] if characters else "narrator"
        outfit = outfits.get(lead, "")
        line = (
            f"Scene {i + 1}. {premise.strip()} "
            f"Focus on {lead}"
            + (f" in {outfit} outfit." if outfit else ".")
        )
        words = line.split()
        if len(words) > per_scene:
            line = " ".join(words[:per_scene])
        scenes.append(
            {
                "index": i,
                "narration": line,
                "focus_character": lead,
                "outfit": outfit,
                "visual_prompt": f"{bible.style_prefix} {line}".strip(),
                "shot_type": "medium",
                "camera_movement": "static",
            }
        )
    out = {
        "title": premise[:80],
        "premise": premise,
        "acts": [
            {"name": "setup", "goal": "Establish stakes"},
            {"name": "confrontation", "goal": "Escalate conflict"},
            {"name": "resolution", "goal": "Episode turn"},
        ],
        "scene_count": budget.scene_count,
        "universe_id": universe_id,
        "series_id": series_id,
        "characters": characters,
        "outfits": outfits,
        "default_aspect_ratio": bible.default_aspect_ratio,
        "scenes": scenes,
        "source": "deterministic_stub",
    }
    if story_mode is not None:
        out["story_mode"] = story_mode
    if episode_number is not None:
        out["episode_number"] = episode_number
    if planned_episodes is not None:
        out["planned_episodes"] = planned_episodes
    return out


def _load_beat_sheet_prompts() -> tuple[str, str]:
    cfg = get_prompts_config().get("cinema_beat_sheet", {})
    system = (cfg.get("system") or "").strip()
    user_tmpl = (cfg.get("user_template") or "").strip()
    if not system or not user_tmpl:
        raise ValueError("cinema_beat_sheet prompts missing in prompts.yaml")
    return system, user_tmpl


def _parse_llm_json(content: str) -> dict | None:
    text = content.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        match = _JSON_BLOCK_RE.search(text)
        if match:
            try:
                return json.loads(match.group(0))
            except json.JSONDecodeError:
                return None
    return None


def _resolve_script_model() -> str:
    from core.config import resolve_model_setting

    return resolve_model_setting(
        "OPENROUTER_SCRIPT_MODEL",
        "cinema.script_model",
        "script_model",
        "google/gemini-3.1-flash-lite",
        prefer_budget=True,
    )


def _request_llm_beat_sheet(
    *,
    premise: str,
    budget: DurationBudget,
    universe_id: str,
    characters: list[str],
    outfits: dict[str, str],
    bible: UniverseBible,
    series_id: str | None,
    plot_mandates: list[str] | None = None,
    prior_episodes_context: str | None = None,
) -> dict | None:
    system, user_tmpl = _load_beat_sheet_prompts()
    user_content = user_tmpl.format(
        premise=premise,
        universe_id=universe_id,
        series_id=series_id or "none",
        style_prefix=bible.style_prefix or "",
        characters=", ".join(characters),
        outfits=json.dumps(outfits),
        duration_sec=int(budget.max_duration_seconds),
        scene_count=budget.scene_count,
        words_per_scene=budget.words_per_scene_ceiling,
    )
    if plot_mandates:
        bullets = "\n".join(f"- {m.strip()}" for m in plot_mandates if m and m.strip())
        if bullets:
            user_content += f"\n\nCreator Plot Mandates (MUST honor in the story):\n{bullets}"
    if prior_episodes_context and prior_episodes_context.strip():
        user_content += (
            "\n\nPreviously on this universe & Story Format Directive:\n"
            f"{prior_episodes_context.strip()}"
        )
    # Try Colab Compute Hub LLM first (GPU Ollama or TPU v5e-1 transformers)
    try:
        from services.compute_hub.llm_hook import try_hub_llm

        hub_raw = try_hub_llm(system, user_content, task_label="cinema_beat_sheet", max_tokens=8000)
        if hub_raw:
            parsed_hub = _parse_llm_json(hub_raw)
            if parsed_hub:
                errs = validate_beat_sheet_payload(parsed_hub, expected_scene_count=budget.scene_count)
                if not errs:
                    parsed_hub["source"] = "colab_hub_llm"
                    return normalize_beat_sheet(
                        parsed_hub,
                        premise=premise,
                        universe_id=universe_id,
                        series_id=series_id,
                        characters=characters,
                        outfits=outfits,
                        default_aspect_ratio=bible.default_aspect_ratio,
                    )
    except Exception as exc:
        logger.debug("Colab Hub beat sheet skipped: %s", exc)

    api_key = _get_openrouter_api_key()
    if not api_key:
        return None
    model_id = _resolve_script_model()
    payload = {
        "model": model_id,
        "max_tokens": 8000,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user_content},
        ],
    }
    emit_route_decision(
        task_type="llm_batch",
        scene_index=None,
        chosen_backend="openrouter",
        reason="cinema_beat_sheet",
        extra={"model": model_id},
    )
    t0 = time.monotonic()
    try:
        response = requests.post(
            API_URL,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json=payload,
            timeout=120,
        )
        data = response.json()
        usage = data.get("usage") if isinstance(data.get("usage"), dict) else {}
        if "choices" not in data:
            emit_model_io(
                provider="openrouter",
                model=model_id,
                prompt=user_content,
                params={"task_label": "cinema_beat_sheet"},
                response_preview=str(data)[:500],
                latency_ms=(time.monotonic() - t0) * 1000.0,
                http_status=response.status_code,
                status="error",
                error_category="unexpected_response",
            )
            logger.error("Beat sheet LLM unexpected response: %s", data)
            return None
        raw = data["choices"][0]["message"]["content"]
        emit_model_io(
            provider="openrouter",
            model=model_id,
            prompt=user_content,
            params={"task_label": "cinema_beat_sheet"},
            response_preview=raw,
            latency_ms=(time.monotonic() - t0) * 1000.0,
            tokens_in=usage.get("prompt_tokens"),
            tokens_out=usage.get("completion_tokens"),
            estimated_usd=usage.get("cost") if isinstance(usage.get("cost"), (int, float)) else 0.0,
            http_status=response.status_code,
            status="ok",
        )
        parsed = _parse_llm_json(raw)
        if not parsed:
            logger.warning("Beat sheet LLM returned non-JSON; using stub")
            return None
        errors = validate_beat_sheet_payload(parsed, expected_scene_count=budget.scene_count)
        if errors:
            logger.warning("Beat sheet validation failed: %s", errors)
            return None
        parsed["source"] = "llm"
        return normalize_beat_sheet(
            parsed,
            premise=premise,
            universe_id=universe_id,
            series_id=series_id,
            characters=characters,
            outfits=outfits,
            default_aspect_ratio=bible.default_aspect_ratio,
        )
    except Exception as exc:
        emit_model_io(
            provider="openrouter",
            model=model_id,
            prompt=user_content,
            params={"task_label": "cinema_beat_sheet"},
            response_preview=str(exc),
            latency_ms=(time.monotonic() - t0) * 1000.0,
            status="error",
            error_category=type(exc).__name__,
        )
        logger.error("Beat sheet LLM request failed: %s", exc)
        return None


def build_beat_sheet(
    *,
    premise: str,
    budget: DurationBudget,
    universe_id: str,
    characters: list[str],
    outfits: dict[str, str],
    bible: UniverseBible,
    series_id: str | None = None,
    plot_mandates: list[str] | None = None,
    prior_episodes_context: str | None = None,
    story_mode: str | None = None,
    episode_number: int | None = None,
    planned_episodes: int | None = None,
    force_stub: bool = False,
) -> dict:
    """Beat sheet via LLM when configured; deterministic stub fallback."""
    if not force_stub and os.getenv("CLAWUPLOAD_CINEMA_BEAT_STUB", "").lower() not in ("1", "true", "yes"):
        llm_sheet = _request_llm_beat_sheet(
            premise=premise,
            budget=budget,
            universe_id=universe_id,
            characters=characters,
            outfits=outfits,
            bible=bible,
            series_id=series_id,
            plot_mandates=plot_mandates,
            prior_episodes_context=prior_episodes_context,
        )
        if llm_sheet:
            if story_mode is not None:
                llm_sheet.setdefault("story_mode", story_mode)
            if episode_number is not None:
                llm_sheet.setdefault("episode_number", episode_number)
            if planned_episodes is not None:
                llm_sheet.setdefault("planned_episodes", planned_episodes)
            return llm_sheet
    return _deterministic_beat_sheet(
        premise=premise,
        budget=budget,
        universe_id=universe_id,
        characters=characters,
        outfits=outfits,
        bible=bible,
        series_id=series_id,
        story_mode=story_mode,
        episode_number=episode_number,
        planned_episodes=planned_episodes,
    )