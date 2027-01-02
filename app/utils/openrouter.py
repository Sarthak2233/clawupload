"""Shared OpenRouter HTTP helpers and error classification."""

from __future__ import annotations

import os
from typing import Any

import requests

from core.logger import get_logger

logger = get_logger(__name__)

def get_openrouter_api_key() -> str:
    return os.getenv("OPENROUTER_API_KEY", "").strip()


class OpenRouterError(Exception):
    """Base error for OpenRouter API failures."""

    def __init__(self, message: str, *, status_code: int | None = None, category: str = "unknown"):
        super().__init__(message)
        self.status_code = status_code
        self.category = category


def openrouter_headers(*, referer: str = "https://clawupload.local", title: str = "ClawUpload") -> dict[str, str]:
    return {
        "Authorization": f"Bearer {get_openrouter_api_key()}",
        "Content-Type": "application/json",
        "HTTP-Referer": referer,
        "X-Title": title,
    }


def _safe_error_body(response: requests.Response) -> str:
    try:
        data = response.json()
        if isinstance(data, dict):
            err = data.get("error")
            if isinstance(err, dict):
                return str(err.get("message") or err)
            return str(data.get("message") or data)
        return str(data)[:500]
    except Exception:
        return (response.text or "")[:500]


def classify_openrouter_failure(status_code: int, body: str) -> str:
    text = body.lower()
    if status_code in (401, 403):
        return "auth"
    if status_code == 402 or "credit" in text or "balance" in text or "payment" in text:
        return "billing"
    if status_code == 404 or "model" in text and "not found" in text:
        return "model"
    if status_code == 429:
        return "rate_limit"
    if status_code >= 500:
        return "server"
    return "client"


def raise_for_openrouter_response(response: requests.Response, *, context: str) -> dict[str, Any]:
    """Parse JSON and raise OpenRouterError on non-2xx responses."""
    body_preview = _safe_error_body(response)
    if not response.ok:
        category = classify_openrouter_failure(response.status_code, body_preview)
        message = f"{context} failed ({response.status_code}, {category}): {body_preview}"
        logger.error(message)
        raise OpenRouterError(message, status_code=response.status_code, category=category)
    try:
        return response.json()
    except ValueError as exc:
        raise OpenRouterError(f"{context} returned non-JSON response.") from exc
