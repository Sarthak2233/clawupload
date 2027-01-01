"""Post-render Director Critic running on CPU + OpenRouter multimodal LLM (GPU OFF $0/hr)."""

from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path
from typing import Any, Callable

import requests

from core.config import resolve_model_setting
from core.constants import API_URL
from core.logger import get_logger
from services.cinema.edit_notes import EditPlan, build_edit_plan
from services.observability.run_trace import emit_model_io

logger = get_logger(__name__)
_JSON_RE = re.compile(r"\{[\s\S]*\}")


def extract_review_frames(video_path: str, timeline_map: list[dict[str, Any]], out_dir: Path) -> list[str]:
    """Sample start/mid/end JPEG frames per shot via FFmpeg for multimodal critic review."""
    if not video_path or not os.path.isfile(video_path):
        return []
    out_dir.mkdir(parents=True, exist_ok=True)
    extracted: list[str] = []
    for entry in timeline_map[:24]:
        idx = int(entry["shot_index"])
        s = float(entry["start_sec"])
        e = float(entry["end_sec"])
        mid = round((s + e) / 2.0, 2)
        for tag, ts in (("start", s), ("mid", mid), ("end", max(s, e - 0.1))):
            dest = out_dir / f"shot_{idx:03d}_{tag}.jpg"
            cmd = [
                "ffmpeg",
                "-y",
                "-loglevel",
                "error",
                "-ss",
                f"{ts:.2f}",
                "-i",
                video_path,
                "-frames:v",
                "1",
                "-q:v",
                "4",
                str(dest),
            ]
            try:
                res = subprocess.run(cmd, capture_output=True, text=True, timeout=15, check=False)
                if res.returncode == 0 and dest.is_file() and dest.stat().st_size > 0:
                    extracted.append(str(dest))
            except Exception:
                continue
    return extracted


def _resolve_critic_model() -> str:
    override = os.getenv("CLAWUPLOAD_CRITIC_MODEL", "").strip()
    if override:
        return override
    try:
        from core.state import state

        st_val = str(state.get("cinema.critic_model") or "").strip()
        if st_val:
            return st_val
    except Exception:
        pass
    return resolve_model_setting(
        "OPENROUTER_SCRIPT_MODEL",
        "cinema.script_model",
        "script_model",
        "google/gemini-3.1-flash-lite",
        prefer_budget=True,
    )


def _rule_based_fallback(
    *,
    video_path: str,
    timeline_map: list[dict[str, Any]],
    lipsync_pending_shots: list[int] | None = None,
) -> dict[str, Any]:
    notes: list[dict[str, Any]] = []
    pending_set = set(lipsync_pending_shots or [])
    by_idx = {int(t["shot_index"]): t for t in timeline_map}
    for s_idx in sorted(pending_set):
        t = by_idx.get(s_idx, {"start_sec": 0.0, "end_sec": 5.0, "start_frame": 0, "end_frame": 120})
        notes.append(
            {
                "shot_index": s_idx,
                "start_sec": t["start_sec"],
                "end_sec": t["end_sec"],
                "start_frame": t["start_frame"],
                "end_frame": t["end_frame"],
                "severity": "warn",
                "issue_type": "lipsync_lag",
                "action": "musetalk_lipsync",
                "layer": "gpu_lipsync",
                "params": {},
                "rationale": "Talking close-up awaiting MuseTalk lip-sync pass.",
            }
        )
    if not video_path or not os.path.isfile(video_path):
        target = timeline_map[0] if timeline_map else {"shot_index": 0, "start_sec": 0.0, "end_sec": 5.0, "start_frame": 0, "end_frame": 120}
        notes.append(
            {
                "shot_index": int(target["shot_index"]),
                "start_sec": target["start_sec"],
                "end_sec": target["end_sec"],
                "start_frame": target["start_frame"],
                "end_frame": target["end_frame"],
                "severity": "error",
                "issue_type": "artifact",
                "action": "comfy_regen_clip",
                "layer": "gpu_comfy",
                "params": {},
                "rationale": "Rendered video missing on disk.",
            }
        )
    return {"verdict": "needs_reedit" if notes else "pass", "notes": notes}


def _call_openrouter_critic(context: dict[str, Any]) -> dict[str, Any] | None:
    api_key = os.getenv("OPENROUTER_API_KEY", "").strip()
    if not api_key:
        return None
    model = _resolve_critic_model()
    sys_prompt = (
        "You are a film Director & Post-Production Critic. Compare each shot's rendered state "
        "against its DoP contract (shot_size, eyeline, lighting, focus_character). "
        "Return strict JSON only: {\"verdict\": \"pass|needs_reedit\", \"notes\": ["
        "{\"shot_index\": int, \"start_sec\": float, \"end_sec\": float, \"start_frame\": int, "
        "\"end_frame\": int, \"severity\": \"info|warn|error\", \"issue_type\": str, "
        "\"action\": \"trim_tail|trim_head|audio_slip|color_grade|static_camera|comfy_inpaint|"
        "comfy_ipadapter|comfy_controlnet|comfy_regen_still|comfy_regen_clip|musetalk_lipsync|"
        "comfy_upscale|rife_interpolate\", \"params\": {}, \"prompt_patch\": str|null, \"rationale\": str}]}"
    )
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": sys_prompt},
            {"role": "user", "content": json.dumps(context, indent=2)},
        ],
        "temperature": 0.2,
    }
    try:
        resp = requests.post(
            API_URL,
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json=payload,
            timeout=60,
        )
        resp.raise_for_status()
        content = str(resp.json()["choices"][0]["message"]["content"] or "")
        emit_model_io(
            provider="openrouter",
            model=model,
            prompt=f"director_critic pass={context.get('pass_index')}",
            response_preview=content[:300],
        )
        m = _JSON_RE.search(content)
        if m:
            parsed = json.loads(m.group(0))
            if isinstance(parsed, dict):
                return parsed
    except Exception as exc:
        logger.warning("OpenRouter Director Critic unavailable (%s); using rule-based fallback.", exc)
    return None


def critique_movie_render(
    *,
    run_dir: Path | str,
    video_path: str,
    beat_sheet: dict[str, Any],
    shot_list: dict[str, Any],
    timeline_map: list[dict[str, Any]],
    pass_index: int = 1,
    video_version: str = "",
    critic_fn: Callable[[dict[str, Any]], dict[str, Any]] | None = None,
    extract_frames: bool = True,
    lipsync_pending_shots: list[int] | None = None,
) -> EditPlan:
    """Critique a rendered movie against its DoP contract and persist edit_notes_v{pass}.json."""
    out_dir = Path(run_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    frames = (
        extract_review_frames(video_path, timeline_map, out_dir / f"review_frames_v{pass_index}")
        if extract_frames
        else []
    )
    context = {
        "pass_index": pass_index,
        "video_path": video_path,
        "frame_count": len(frames),
        "frames_sampled": frames[:48],
        "timeline_map": timeline_map,
        "scene_count": len(beat_sheet.get("scenes") or []),
        "shot_count": len(shot_list.get("scenes") or []),
    }
    raw: dict[str, Any] | None = None
    if critic_fn is not None:
        raw = critic_fn(context)
    else:
        raw = _call_openrouter_critic(context)
    if raw is None:
        raw = _rule_based_fallback(
            video_path=video_path,
            timeline_map=timeline_map,
            lipsync_pending_shots=lipsync_pending_shots,
        )

    ver = video_version or f"v{pass_index}"
    plan = build_edit_plan(pass_index, ver, str(raw.get("verdict") or ""), list(raw.get("notes") or []))
    notes_path = out_dir / f"edit_notes_v{pass_index}.json"
    notes_path.write_text(json.dumps(plan.to_dict(), indent=2), encoding="utf-8")
    return plan
