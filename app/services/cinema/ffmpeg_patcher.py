"""$0 CPU FFmpeg patcher for trim_head, trim_tail, audio_slip, and subtle color_grade edits."""

from __future__ import annotations

import os
import subprocess
from collections import defaultdict
from pathlib import Path
from typing import Any

from core.logger import get_logger

logger = get_logger(__name__)

_LUT_FILTERS = {
    "teal_amber_noir": "eq=contrast=1.08:saturation=0.92:brightness=-0.02",
    "warm_cinema": "eq=contrast=1.04:saturation=1.06:brightness=0.01",
    "cool_thriller": "eq=contrast=1.06:saturation=0.88:brightness=-0.01",
}


def apply_cpu_edit_notes(clips_dir: str, cpu_notes: list[dict[str, Any]], *, timeout: int = 60) -> list[int]:
    """Apply CPU-only FFmpeg fixes per shot into scene_XXX_patched.mp4 (never overwrites originals)."""
    grouped: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for note in cpu_notes:
        if str(note.get("layer") or "ffmpeg_cpu") == "ffmpeg_cpu":
            grouped[int(note.get("shot_index", 0))].append(note)

    patched_indices: list[int] = []
    for shot_idx, notes in sorted(grouped.items()):
        src = Path(clips_dir) / f"scene_{shot_idx:03d}.mp4"
        if not src.is_file():
            logger.warning("Skipping CPU patch for shot %d: missing %s", shot_idx, src)
            continue
        dst = Path(clips_dir) / f"scene_{shot_idx:03d}_patched.mp4"
        trim_head = 0.0
        trim_tail = 0.0
        audio_slip_ms = 0.0
        vf_parts: list[str] = []

        for n in notes:
            act = str(n.get("action") or "")
            params = n.get("params") or {}
            if act == "trim_head":
                trim_head += max(0.0, float(params.get("trim_sec", 0.0)))
            elif act == "trim_tail":
                trim_tail += max(0.0, float(params.get("trim_sec", 0.0)))
            elif act == "audio_slip":
                audio_slip_ms += float(params.get("delta_ms", 0.0))
            elif act == "color_grade":
                lut = str(params.get("lut") or "").strip().lower()
                vf_parts.append(_LUT_FILTERS.get(lut, "eq=contrast=1.04:saturation=1.02"))

        cmd = ["ffmpeg", "-y", "-loglevel", "error"]
        if trim_head > 0:
            cmd.extend(["-ss", f"{trim_head:.3f}"])
        if abs(audio_slip_ms) > 0.1:
            cmd.extend(["-itsoffset", f"{audio_slip_ms / 1000.0:.3f}", "-i", str(src), "-i", str(src)])
            cmd.extend(["-map", "0:v:0", "-map", "1:a:0?"])
        else:
            cmd.extend(["-i", str(src)])
        if trim_tail > 0:
            # Optional safe duration clamp when caller supplies base_duration_sec.
            base_dur = next(
                (float((n.get("params") or {}).get("base_duration_sec", 0.0)) for n in notes if (n.get("params") or {}).get("base_duration_sec")),
                0.0,
            )
            if base_dur > trim_head + trim_tail:
                cmd.extend(["-t", f"{base_dur - trim_head - trim_tail:.3f}"])
        if vf_parts:
            cmd.extend(["-vf", ",".join(vf_parts)])
        cmd.extend(["-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-c:a", "aac", str(dst)])

        try:
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=False)
            if res.returncode == 0 and dst.is_file() and os.path.getsize(dst) > 0:
                patched_indices.append(shot_idx)
            else:
                logger.warning("FFmpeg patch failed for shot %d: %s", shot_idx, str(res.stderr)[:300])
        except Exception as exc:
            logger.warning("FFmpeg patch error for shot %d: %s", shot_idx, exc)

    return patched_indices
