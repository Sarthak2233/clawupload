"""Shared opt-in Colab Compute Hub LLM hook (Ollama on GPU or transformers/torch_tpu on TPU v5e-1)."""

from __future__ import annotations

import hashlib
import json

from core.logger import get_logger
from services.compute_hub.client import ComputeHubClient, should_route_to_hub
from services.compute_hub.models import HubJob

logger = get_logger(__name__)


def try_hub_llm(
    system_prompt: str,
    user_prompt: str,
    *,
    task_label: str = "generic",
    max_tokens: int = 1200,
) -> str | None:
    """Return LLM text from Colab Hub when online and routed; else None for instant OpenRouter failover."""
    if not should_route_to_hub("llm_batch"):
        from services.observability.run_trace import emit_route_decision

        emit_route_decision(
            task_type="llm_batch",
            scene_index=None,
            chosen_backend="openrouter",
            reason="route_toggle_off",
            extra={"task_label": task_label},
        )
        return None
    try:
        digest = hashlib.sha256(
            f"llm|{task_label}|{system_prompt}|{user_prompt}|{max_tokens}".encode("utf-8")
        ).hexdigest()[:12]
        job = HubJob(
            job_id=f"llm_{digest}",
            project="clawupload",
            task_type="llm_batch",
            preferred_gpu_tier="T4_light",
            inputs={
                "task_label": task_label,
                "system_prompt": system_prompt,
                "user_prompt": user_prompt,
                "max_tokens": int(max_tokens),
            },
        )
        res = ComputeHubClient().request_and_wait(job, enqueue_if_offline=False)
        if res.status != "hit" or not res.paths:
            return None
        for path in res.paths:
            if path.name == "llm_response.txt" or path.suffix.lower() == ".txt":
                text = path.read_text(encoding="utf-8").strip()
                if text:
                    return text
        for path in res.paths:
            if path.suffix.lower() == ".json":
                data = json.loads(path.read_text(encoding="utf-8"))
                text = str(data.get("text") or data.get("content") or "").strip()
                if text:
                    return text
    except Exception as exc:
        logger.debug("Colab Hub LLM check skipped: %s", exc)
    return None
