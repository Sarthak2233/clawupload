from __future__ import annotations

import json
import os
import time
import uuid
from pathlib import Path
from typing import Any

import requests

from core.logger import get_logger

logger = get_logger(__name__)


def _load_workflow_template() -> dict[str, Any]:
    path = os.getenv("COMFYUI_WORKFLOW_STILL_JSON", "").strip()
    if path and Path(path).is_file():
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    wf_id = os.getenv("COMFYUI_WORKFLOW_STILL_ID", "").strip()
    if wf_id:
        return {"__workflow_id__": wf_id}
    raise FileNotFoundError(
        "Set COMFYUI_WORKFLOW_STILL_JSON (exported API workflow) or COMFYUI_WORKFLOW_STILL_ID"
    )


def inject_prompt(workflow: dict[str, Any], prompt: str) -> dict[str, Any]:
    """Replace {{PROMPT}} placeholders in string values (operator-owned workflow)."""
    blob = json.dumps(workflow)

    def repl(obj: Any) -> Any:
        if isinstance(obj, dict):
            return {k: repl(v) for k, v in obj.items()}
        if isinstance(obj, list):
            return [repl(x) for x in obj]
        if isinstance(obj, str):
            return obj.replace("{{PROMPT}}", prompt)
        return obj

    if "{{PROMPT}}" in blob:
        return repl(workflow)
    return workflow


def queue_prompt(base_url: str, workflow: dict[str, Any], *, client_id: str | None = None) -> str:
    url = base_url.rstrip("/") + "/prompt"
    payload = {"prompt": workflow, "client_id": client_id or str(uuid.uuid4())}
    r = requests.post(url, json=payload, timeout=60)
    r.raise_for_status()
    data = r.json()
    prompt_id = data.get("prompt_id")
    if not prompt_id:
        raise RuntimeError(f"ComfyUI missing prompt_id: {data}")
    return str(prompt_id)


def wait_for_output(
    base_url: str,
    prompt_id: str,
    *,
    timeout_sec: float = 120.0,
    poll_interval: float = 1.0,
) -> dict[str, Any]:
    history_url = base_url.rstrip("/") + f"/history/{prompt_id}"
    deadline = time.time() + timeout_sec
    while time.time() < deadline:
        r = requests.get(history_url, timeout=10)
        if r.ok:
            hist = r.json()
            if prompt_id in hist:
                return hist[prompt_id]
        time.sleep(poll_interval)
    raise TimeoutError(f"ComfyUI history timeout for prompt {prompt_id}")


def download_first_image(base_url: str, history_entry: dict[str, Any], output_path: str) -> str:
    outputs = history_entry.get("outputs") or {}
    for node_out in outputs.values():
        images = node_out.get("images") or []
        if not images:
            continue
        img = images[0]
        params = {
            "filename": img["filename"],
            "subfolder": img.get("subfolder", ""),
            "type": img.get("type", "output"),
        }
        view_url = base_url.rstrip("/") + "/view"
        r = requests.get(view_url, params=params, timeout=60)
        r.raise_for_status()
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, "wb") as f:
            f.write(r.content)
        return output_path
    raise RuntimeError("ComfyUI history contained no image outputs")


def generate_still_via_comfy(
    base_url: str,
    prompt: str,
    *,
    output_path: str,
    refs: list[str] | None = None,
) -> str:
    wf = _load_workflow_template()
    if wf.get("__workflow_id__"):
        raise NotImplementedError(
            "COMFYUI_WORKFLOW_STILL_ID requires COMFYUI_WORKFLOW_STILL_JSON export for API queue"
        )
    if refs:
        logger.info("ComfyUI still: %d reference paths (workflow must consume via operator graph)", len(refs))
    workflow = inject_prompt(wf, prompt)
    prompt_id = queue_prompt(base_url, workflow)
    hist = wait_for_output(base_url, prompt_id)
    return download_first_image(base_url, hist, output_path)