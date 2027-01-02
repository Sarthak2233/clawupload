"""Frame-accurate edit notes schema and timeline_map builder for Director Critic re-edits."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Literal

EditLayer = Literal["ffmpeg_cpu", "gpu_comfy", "gpu_lipsync", "gpu_master"]
EditSeverity = Literal["info", "warn", "error"]
EditVerdict = Literal["pass", "needs_reedit", "escalate_human"]

CPU_ACTIONS = {"trim_head", "trim_tail", "audio_slip", "color_grade", "static_camera"}
GPU_COMFY_ACTIONS = {
    "comfy_regen_still",
    "comfy_inpaint",
    "comfy_ipadapter",
    "comfy_controlnet",
    "comfy_regen_clip",
}
GPU_LIPSYNC_ACTIONS = {"musetalk_lipsync"}
GPU_MASTER_ACTIONS = {"comfy_upscale", "rife_interpolate"}
ALL_EDIT_ACTIONS = CPU_ACTIONS | GPU_COMFY_ACTIONS | GPU_LIPSYNC_ACTIONS | GPU_MASTER_ACTIONS


def infer_layer(action: str) -> EditLayer:
    act = str(action or "").strip().lower()
    if act in CPU_ACTIONS:
        return "ffmpeg_cpu"
    if act in GPU_LIPSYNC_ACTIONS:
        return "gpu_lipsync"
    if act in GPU_MASTER_ACTIONS:
        return "gpu_master"
    return "gpu_comfy"


def action_to_task_type(action: str) -> str:
    act = str(action or "").strip().lower()
    if act == "comfy_regen_still":
        return "comfy_still"
    if act == "comfy_regen_clip":
        return "comfy_clip"
    if act in ALL_EDIT_ACTIONS - CPU_ACTIONS:
        return act
    return "comfy_clip"


@dataclass
class EditNote:
    shot_index: int
    start_sec: float
    end_sec: float
    start_frame: int
    end_frame: int
    severity: str = "warn"
    issue_type: str = "continuity"
    action: str = "comfy_regen_clip"
    layer: str = "gpu_comfy"
    params: dict[str, Any] = field(default_factory=dict)
    prompt_patch: str | None = None
    rationale: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> "EditNote":
        action = str(raw.get("action") or "comfy_regen_clip").strip().lower()
        if action not in ALL_EDIT_ACTIONS:
            action = "comfy_regen_clip"
        layer = str(raw.get("layer") or infer_layer(action)).strip().lower()
        return cls(
            shot_index=int(raw.get("shot_index", 0)),
            start_sec=round(float(raw.get("start_sec", 0.0)), 3),
            end_sec=round(float(raw.get("end_sec", 0.0)), 3),
            start_frame=int(raw.get("start_frame", 0)),
            end_frame=int(raw.get("end_frame", 0)),
            severity=str(raw.get("severity") or "warn"),
            issue_type=str(raw.get("issue_type") or "continuity"),
            action=action,
            layer=layer,
            params=dict(raw.get("params") or {}),
            prompt_patch=str(raw["prompt_patch"]).strip() if raw.get("prompt_patch") else None,
            rationale=str(raw.get("rationale") or ""),
        )


@dataclass
class EditPlan:
    pass_index: int
    video_version: str
    verdict: str
    notes: list[EditNote] = field(default_factory=list)
    cpu_notes: list[EditNote] = field(default_factory=list)
    gpu_notes: list[EditNote] = field(default_factory=list)
    dirty_shots: list[int] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "pass_index": self.pass_index,
            "video_version": self.video_version,
            "verdict": self.verdict,
            "dirty_shots": self.dirty_shots,
            "cpu_notes": [n.to_dict() for n in self.cpu_notes],
            "gpu_notes": [n.to_dict() for n in self.gpu_notes],
            "notes": [n.to_dict() for n in self.notes],
        }


def build_edit_plan(pass_index: int, video_version: str, verdict: str, raw_notes: list[dict[str, Any]]) -> EditPlan:
    notes = [EditNote.from_dict(r) for r in raw_notes]
    cpu_notes = [n for n in notes if n.layer == "ffmpeg_cpu"]
    gpu_notes = [n for n in notes if n.layer != "ffmpeg_cpu"]
    dirty = sorted({n.shot_index for n in gpu_notes})
    eff_verdict = verdict if verdict in ("pass", "needs_reedit", "escalate_human") else (
        "needs_reedit" if notes else "pass"
    )
    return EditPlan(
        pass_index=pass_index,
        video_version=video_version,
        verdict=eff_verdict,
        notes=notes,
        cpu_notes=cpu_notes,
        gpu_notes=gpu_notes,
        dirty_shots=dirty,
    )


def build_timeline_map(
    shot_list: dict[str, Any] | None,
    *,
    default_shot_sec: float = 5.0,
    fps: float = 24.0,
) -> list[dict[str, Any]]:
    """Compute exact start/end seconds and frame indices for every shot."""
    shots = (shot_list or {}).get("scenes") or []
    cur_sec = 0.0
    out: list[dict[str, Any]] = []
    for pos, shot in enumerate(shots):
        idx = int(shot.get("index", pos))
        dur = max(0.2, float(shot.get("duration") or shot.get("duration_sec") or default_shot_sec))
        start_s = round(cur_sec, 3)
        end_s = round(cur_sec + dur, 3)
        out.append(
            {
                "shot_index": idx,
                "scene_index": shot.get("scene_index", idx),
                "start_sec": start_s,
                "end_sec": end_s,
                "start_frame": int(round(start_s * fps)),
                "end_frame": int(round(end_s * fps)),
                "duration_sec": round(dur, 3),
                "shot_size": shot.get("shot_size") or shot.get("shot_type") or "MS",
                "eyeline": shot.get("eyeline") or "",
                "focus_character": shot.get("focus_character") or "",
                "location_id": shot.get("location_id") or "",
                "lighting": shot.get("lighting") or "",
            }
        )
        cur_sec += dur
    return out
