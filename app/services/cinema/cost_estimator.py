"""Deterministic pre-run movie cost estimator and atomic hard spend ledger."""

from __future__ import annotations

import json
import os
import tempfile
import threading
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from core.config import load_config
from core.logger import get_logger
from services.observability.run_trace import emit_spend_gate

logger = get_logger(__name__)

_DEFAULT_VIDEO_RATE = 0.143
_DEFAULT_STILL_RATE = 0.0336
_DEFAULT_DEPOSIT_FEE_PCT = 5.5
_DEFAULT_CAP_USD = 20.0
_DEFAULT_FAILOVER_BY_RES = {
    "480p": "alibaba/happywan",
    "720p": "google/gemini-omni-1.2-flash",
}


def _load_caps() -> dict[str, Any]:
    try:
        return load_config("model_capabilities") or {}
    except Exception:
        return {}


def get_deposit_fee_multiplier() -> float:
    caps = _load_caps()
    raw = caps.get("openrouter_deposit_fee_pct", _DEFAULT_DEPOSIT_FEE_PCT)
    try:
        pct = float(raw)
    except (TypeError, ValueError):
        pct = _DEFAULT_DEPOSIT_FEE_PCT
    return 1.0 + max(0.0, pct) / 100.0


def resolve_lipsync_failover_model(resolution: str = "720p", override: str | None = None) -> str:
    """Resolve cheapest OpenRouter native lip-sync failover model for target resolution."""
    if override and override.strip():
        return override.strip()
    env_override = os.getenv("CLAWUPLOAD_LIPSYNC_FAILOVER_MODEL", "").strip()
    if env_override:
        return env_override
    try:
        from core.state import state

        st_val = str(state.get("cinema.lipsync_failover_model") or "").strip()
        if st_val:
            return st_val
    except Exception:
        pass
    caps = _load_caps()
    table = caps.get("lipsync_failover") or _DEFAULT_FAILOVER_BY_RES
    res_key = "480p" if str(resolution).strip().lower() == "480p" else "720p"
    return str(table.get(res_key) or _DEFAULT_FAILOVER_BY_RES[res_key])


def video_rate_per_sec(model: str, resolution: str = "720p") -> float:
    try:
        from utils.openrouter_pricing import resolve_video_pricing

        return float(resolve_video_pricing(model, resolution).usd_per_sec)
    except Exception:
        pass
    caps = _load_caps()
    pricing = caps.get("pricing_per_sec") or {}
    model_rates = pricing.get(model)
    res_key = str(resolution or "720p").strip().lower()
    if isinstance(model_rates, dict):
        if res_key in model_rates:
            return float(model_rates[res_key])
        if "720p" in model_rates:
            return float(model_rates["720p"])
        if model_rates:
            return float(next(iter(model_rates.values())))
    return _DEFAULT_VIDEO_RATE


def still_rate_usd(model: str) -> float:
    try:
        from utils.openrouter_pricing import resolve_image_pricing

        return float(resolve_image_pricing(model).usd_per_image)
    except Exception:
        pass
    caps = _load_caps()
    rates = caps.get("still_pricing_usd") or {}
    if model in rates:
        return float(rates[model])
    return float(rates.get("default", _DEFAULT_STILL_RATE))


def resolve_max_movie_cost_usd(override: float | None = None) -> float:
    if override is not None:
        return max(0.0, float(override))
    env_val = os.getenv("CLAWUPLOAD_MAX_MOVIE_COST_USD", "").strip()
    if env_val:
        try:
            return max(0.0, float(env_val))
        except ValueError:
            pass
    try:
        from core.state import state

        st_val = state.get("cinema.max_movie_cost_usd", _DEFAULT_CAP_USD)
        return max(0.0, float(st_val))
    except Exception:
        return _DEFAULT_CAP_USD


def estimate_clip_cost_usd(model: str, seconds: float, resolution: str = "720p") -> float:
    """Estimated USD cost for a single clip including OpenRouter deposit fee."""
    rate = video_rate_per_sec(model, resolution)
    return round(max(0.0, float(seconds)) * rate * get_deposit_fee_multiplier(), 6)


@dataclass
class MovieCostEstimate:
    duration_sec: float
    scene_count: int
    render_mode: str
    resolution: str
    recommended_model: str
    lipsync_failover_model: str
    stills_usd: float
    video_usd: float
    lipsync_failover_usd: float
    deposit_fee_pct: float
    estimated_usd_1x: float
    estimated_usd_with_retakes: float
    max_movie_cost_usd: float
    within_cap: bool
    hub_online_lipsync: bool
    retake_multiplier: float

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def estimate_movie_cost(
    *,
    duration_sec: float,
    scene_count: int,
    render_mode: str = "hybrid",
    resolution: str = "720p",
    talking_shot_ratio: float = 0.35,
    hub_online_lipsync: bool = False,
    video_model: str = "bytedance/seedance-2.5-flash",
    image_model: str = "google/gemini-3.1-flash-lite-image",
    retake_multiplier: float = 1.5,
    max_movie_cost_usd: float | None = None,
    lipsync_failover_model: str | None = None,
) -> MovieCostEstimate:
    """Compute pre-run projected USD spend for a movie render."""
    dur = max(0.0, float(duration_sec))
    scenes = max(1, int(scene_count))
    mode = "all_video" if str(render_mode).strip().lower() == "all_video" else "hybrid"
    res = "480p" if str(resolution).strip().lower() == "480p" else "720p"
    talk_ratio = min(1.0, max(0.0, float(talking_shot_ratio)))
    retake_mult = max(1.0, float(retake_multiplier))
    cap = resolve_max_movie_cost_usd(max_movie_cost_usd)
    fee_mult = get_deposit_fee_multiplier()
    fee_pct = round((fee_mult - 1.0) * 100.0, 2)

    stills_raw = scenes * still_rate_usd(image_model)
    video_seconds = dur if mode == "all_video" else dur * 0.45
    video_rate = video_rate_per_sec(video_model, res)
    video_raw = video_seconds * video_rate

    failover_model = resolve_lipsync_failover_model(res, override=lipsync_failover_model)
    if hub_online_lipsync:
        lipsync_raw = 0.0
    else:
        failover_rate = video_rate_per_sec(failover_model, res)
        lipsync_raw = video_seconds * talk_ratio * failover_rate

    base_1x = (stills_raw + video_raw + lipsync_raw) * fee_mult
    with_retakes = base_1x * retake_mult

    return MovieCostEstimate(
        duration_sec=dur,
        scene_count=scenes,
        render_mode=mode,
        resolution=res,
        recommended_model=video_model,
        lipsync_failover_model=failover_model,
        stills_usd=round(stills_raw, 4),
        video_usd=round(video_raw, 4),
        lipsync_failover_usd=round(lipsync_raw, 4),
        deposit_fee_pct=fee_pct,
        estimated_usd_1x=round(base_1x, 4),
        estimated_usd_with_retakes=round(with_retakes, 4),
        max_movie_cost_usd=round(cap, 2),
        within_cap=with_retakes <= cap,
        hub_online_lipsync=bool(hub_online_lipsync),
        retake_multiplier=retake_mult,
    )


class MovieSpendLedger:
    """Atomic per-movie spend tracker enforcing max_movie_cost_usd before every paid call."""

    def __init__(self, path: Path | str, *, max_movie_cost_usd: float | None = None) -> None:
        self.path = Path(path)
        self.cap_usd = resolve_max_movie_cost_usd(max_movie_cost_usd)
        self._lock = threading.Lock()
        self.entries: list[dict[str, Any]] = []
        self._load()

    def _load(self) -> None:
        if not self.path.is_file():
            return
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                self.entries = list(raw.get("entries") or [])
        except Exception as exc:
            logger.warning("Could not load spend ledger %s: %s", self.path, exc)

    def _persist(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "cap_usd": round(self.cap_usd, 4),
            "spent_usd": round(self.spent_usd, 6),
            "remaining_usd": round(max(0.0, self.cap_usd - self.spent_usd), 6),
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "entries": self.entries,
        }
        fd, tmp_name = tempfile.mkstemp(prefix=".spend_", suffix=".tmp", dir=str(self.path.parent))
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(payload, f, indent=2)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp_name, self.path)
        except Exception:
            try:
                os.unlink(tmp_name)
            except OSError:
                pass
            raise

    @property
    def spent_usd(self) -> float:
        return round(sum(float(e.get("estimated_usd") or 0.0) for e in self.entries), 6)

    @property
    def remaining_usd(self) -> float:
        return round(max(0.0, self.cap_usd - self.spent_usd), 6)

    def can_spend(self, estimated_usd: float, *, shot_index: int | None = None, kind: str | None = None) -> bool:
        amount = max(0.0, float(estimated_usd))
        allowed = (self.spent_usd + amount) <= (self.cap_usd + 1e-9)
        emit_spend_gate(
            shot_index=shot_index,
            estimated_usd=amount,
            spent_so_far_usd=self.spent_usd,
            cap_usd=self.cap_usd,
            decision="allow" if allowed else "block",
            kind=kind,
        )
        return allowed

    def record(
        self,
        *,
        shot_index: int,
        kind: str,
        model: str,
        seconds: float,
        estimated_usd: float,
        note: str = "",
    ) -> dict[str, Any]:
        entry = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "shot_index": int(shot_index),
            "kind": kind,
            "model": model,
            "seconds": round(float(seconds), 3),
            "estimated_usd": round(max(0.0, float(estimated_usd)), 6),
            "note": note,
        }
        with self._lock:
            self.entries.append(entry)
            self._persist()
        return entry

    def summary(self) -> dict[str, Any]:
        return {
            "cap_usd": round(self.cap_usd, 4),
            "spent_usd": round(self.spent_usd, 6),
            "remaining_usd": round(self.remaining_usd, 6),
            "entry_count": len(self.entries),
            "ledger_path": str(self.path),
        }
