from __future__ import annotations

from dataclasses import dataclass


@dataclass
class DurationBudget:
    max_duration_seconds: float
    scene_count: int
    words_per_scene_ceiling: int
    transition_buffer_sec: float


def compute_budget(max_duration_seconds: float, profile: dict) -> DurationBudget:
    cap = float(profile.get("max_duration_seconds", max_duration_seconds))
    duration = min(max_duration_seconds, cap)
    min_s = float(profile.get("min_duration_seconds", 60))
    duration = max(duration, min_s)
    scene_count = max(4, min(int(duration / 12), int(profile.get("max_scenes", 24))))
    wps = 2.5
    words = int((duration / scene_count) * wps)
    return DurationBudget(
        max_duration_seconds=duration,
        scene_count=scene_count,
        words_per_scene_ceiling=max(20, words),
        transition_buffer_sec=1.5,
    )