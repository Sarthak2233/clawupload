"""Zero-infra structured JSONL tracing for Shorts, Long-form, and Movie runs.

Stores one append-only trace per run at:
    <trace_dir>/<pipeline>/<run_id>/events.jsonl

All secret values and base64 data URLs are scrubbed before disk persistence.
Subprocess workers inherit ``CLAWUPLOAD_TRACE_DIR`` and ``CLAWUPLOAD_RUN_ID``.
"""

from __future__ import annotations

import contextvars
import hashlib
import json
import os
import re
import threading
import time
import uuid
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

_SAFE_ID_RE = re.compile(r"[^A-Za-z0-9._-]+")
_DATA_URL_RE = re.compile(r"data:([a-zA-Z0-9.+/-]+);base64,([A-Za-z0-9+/=_-]+)")
_BEARER_RE = re.compile(r"(Bearer\s+)[A-Za-z0-9._~+/=-]+", re.IGNORECASE)
_SK_KEY_RE = re.compile(r"\bsk-(?:or-)?(?:v\d+-)?[A-Za-z0-9_-]{12,}\b")
_KV_SECRET_RE = re.compile(
    r"((?:api_key|access_token|refresh_token|client_secret|bearer_token|private_key|password|secret|token)\s*[=:]\s*)([^\s,;\"'&]+)",
    re.IGNORECASE,
)
_SECRET_DICT_KEY_RE = re.compile(
    r"(API_KEY|ACCESS_TOKEN|REFRESH_TOKEN|CLIENT_SECRET|BEARER_TOKEN|PRIVATE_KEY|PASSWORD|SECRET|AUTHORIZATION)",
    re.IGNORECASE,
)

_LOCK = threading.Lock()
_MAX_PREVIEW_CHARS = 2000
_OTEL_TRACER: Any = None
_OTEL_INIT_DONE = False


def _get_otel_tracer() -> Any:
    """Lazy opt-in OpenTelemetry tracer; returns None unless CLAWUPLOAD_OTEL_ENDPOINT is set."""
    global _OTEL_TRACER, _OTEL_INIT_DONE
    endpoint = os.getenv("CLAWUPLOAD_OTEL_ENDPOINT", "").strip()
    if not endpoint:
        return None
    if _OTEL_INIT_DONE:
        return _OTEL_TRACER
    _OTEL_INIT_DONE = True
    try:
        from opentelemetry import trace as otel_trace
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import (
            OTLPSpanExporter,
        )
        from opentelemetry.sdk.resources import Resource
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor

        provider = TracerProvider(resource=Resource.create({"service.name": "clawupload"}))
        provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(endpoint=endpoint)))
        otel_trace.set_tracer_provider(provider)
        _OTEL_TRACER = otel_trace.get_tracer("clawupload.run_trace")
    except Exception:
        _OTEL_TRACER = None
    return _OTEL_TRACER


def _mirror_otel_span(name: str, attributes: dict[str, Any]) -> None:
    tracer = _get_otel_tracer()
    if tracer is None:
        return
    try:
        with tracer.start_as_current_span(name) as span:
            for k, v in attributes.items():
                if v is not None:
                    span.set_attribute(k, v if isinstance(v, (str, int, float, bool)) else str(v))
    except Exception:
        return


@dataclass
class ActiveRunTrace:
    run_id: str
    pipeline: str
    channel: str | None = None
    universe_id: str | None = None
    trace_dir: Path = field(default_factory=lambda: get_trace_root())
    started_monotonic: float = field(default_factory=time.monotonic)
    seq: int = 0

    @property
    def events_path(self) -> Path:
        safe_pipe = _sanitize_segment(self.pipeline or "unknown")
        safe_run = _sanitize_segment(self.run_id)
        return self.trace_dir / safe_pipe / safe_run / "events.jsonl"

    @property
    def artifacts_dir(self) -> Path:
        return self.events_path.parent / "artifacts"


_ACTIVE_TRACE: contextvars.ContextVar[ActiveRunTrace | None] = contextvars.ContextVar(
    "clawupload_active_run_trace",
    default=None,
)


def _sanitize_segment(raw: str) -> str:
    cleaned = _SAFE_ID_RE.sub("_", str(raw or "").strip()).strip("._")
    return cleaned[:96] or "unknown"


def get_trace_root() -> Path:
    env_dir = os.getenv("CLAWUPLOAD_TRACE_DIR", "").strip()
    if env_dir:
        return Path(env_dir)
    return Path("output") / "traces"


def current_run_trace() -> ActiveRunTrace | None:
    return _ACTIVE_TRACE.get()


def redact_text(text: str) -> str:
    """Scrub API keys, bearer tokens, secret kv pairs, and inline base64 data URLs."""
    out = _DATA_URL_RE.sub(lambda m: f"<base64:{m.group(1)}:{len(m.group(2))}>", str(text))
    out = _BEARER_RE.sub(r"\1[REDACTED]", out)
    out = _SK_KEY_RE.sub("[REDACTED]", out)
    out = _KV_SECRET_RE.sub(r"\1[REDACTED]", out)
    return out


def redact_value(val: Any) -> Any:
    """Recursively redact dicts, lists, and strings for safe trace storage."""
    if isinstance(val, dict):
        cleaned: dict[str, Any] = {}
        for k, v in val.items():
            key_str = str(k)
            if _SECRET_DICT_KEY_RE.search(key_str):
                cleaned[key_str] = "[REDACTED]"
            else:
                cleaned[key_str] = redact_value(v)
        return cleaned
    if isinstance(val, list):
        return [redact_value(item) for item in val]
    if isinstance(val, tuple):
        return [redact_value(item) for item in val]
    if isinstance(val, str):
        return redact_text(val)
    if isinstance(val, Path):
        return str(val)
    return val


def _bounded_preview(text: str | None, limit: int = _MAX_PREVIEW_CHARS) -> str:
    if not text:
        return ""
    scrubbed = redact_text(text)
    if len(scrubbed) <= limit:
        return scrubbed
    return scrubbed[:limit] + f"...<truncated:{len(scrubbed) - limit}>"


def _maybe_store_full_prompt(trace: ActiveRunTrace, seq: int, prompt: str | None) -> str | None:
    if not prompt:
        return None
    if os.getenv("CLAWUPLOAD_TRACE_FULL_PROMPTS", "").lower() not in ("1", "true", "yes"):
        return None
    try:
        trace.artifacts_dir.mkdir(parents=True, exist_ok=True)
        out = trace.artifacts_dir / f"{seq:04d}_prompt.txt"
        out.write_text(redact_text(prompt), encoding="utf-8")
        return str(out)
    except OSError:
        return None


def _append_event(trace: ActiveRunTrace, event_type: str, payload: dict[str, Any]) -> None:
    trace.seq += 1
    entry: dict[str, Any] = {
        "seq": trace.seq,
        "ts": datetime.now(timezone.utc).isoformat(),
        "run_id": trace.run_id,
        "pipeline": trace.pipeline,
        "event_type": event_type,
        **redact_value(payload),
    }
    line = json.dumps(entry, ensure_ascii=False, default=str) + "\n"
    path = trace.events_path
    with _LOCK:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "a", encoding="utf-8") as f:
            f.write(line)
            f.flush()


def emit_event(event_type: str, payload: dict[str, Any]) -> None:
    """Append an event to the currently bound run trace (no-op if unbound)."""
    trace = _ACTIVE_TRACE.get()
    if trace is None:
        return
    try:
        _append_event(trace, event_type, payload)
    except Exception:
        # Tracing must never crash production pipelines.
        return


def emit_route_decision(
    *,
    task_type: str,
    scene_index: int | None,
    chosen_backend: str,
    reason: str,
    extra: dict[str, Any] | None = None,
) -> None:
    data: dict[str, Any] = {
        "task_type": task_type,
        "scene_index": scene_index,
        "chosen_backend": chosen_backend,
        "reason": reason,
    }
    if extra:
        data.update(extra)
    emit_event("route_decision", data)


def emit_model_io(
    *,
    provider: str,
    model: str,
    prompt: str | None = None,
    params: dict[str, Any] | None = None,
    response_preview: str | None = None,
    output_path: str | None = None,
    output_bytes: int | None = None,
    latency_ms: int | float | None = None,
    tokens_in: int | None = None,
    tokens_out: int | None = None,
    estimated_usd: float | None = None,
    http_status: int | None = None,
    status: str = "ok",
    error_category: str | None = None,
) -> None:
    trace = _ACTIVE_TRACE.get()
    if trace is None:
        return
    prompt_text = prompt or ""
    prompt_sha = hashlib.sha256(prompt_text.encode("utf-8")).hexdigest()[:16] if prompt_text else None
    full_path = _maybe_store_full_prompt(trace, trace.seq + 1, prompt_text)
    if output_bytes is None and output_path and os.path.isfile(output_path):
        try:
            output_bytes = os.path.getsize(output_path)
        except OSError:
            output_bytes = None
    data: dict[str, Any] = {
        "provider": provider,
        "model": model,
        "prompt_sha256": prompt_sha,
        "prompt_preview": _bounded_preview(prompt_text),
        "params": params or {},
        "response_preview": _bounded_preview(response_preview),
        "output_path": output_path,
        "output_bytes": output_bytes,
        "latency_ms": int(latency_ms) if latency_ms is not None else None,
        "tokens_in": tokens_in,
        "tokens_out": tokens_out,
        "estimated_usd": round(float(estimated_usd), 6) if estimated_usd is not None else None,
        "http_status": http_status,
        "status": status,
        "error_category": error_category,
    }
    if full_path:
        data["full_prompt_path"] = full_path
    emit_event("model_io", data)
    _mirror_otel_span(
        f"model_io.{provider}",
        {
            "gen_ai.system": provider,
            "gen_ai.request.model": model,
            "gen_ai.usage.input_tokens": tokens_in,
            "gen_ai.usage.output_tokens": tokens_out,
            "clawupload.run_id": trace.run_id,
            "clawupload.pipeline": trace.pipeline,
            "clawupload.estimated_usd": data["estimated_usd"],
            "clawupload.status": status,
        },
    )


def emit_frame_chain(
    *,
    shot_index: int,
    location_id: str | None,
    anchor_source: str,
    first_frame_path: str | None,
) -> None:
    emit_event(
        "frame_chain",
        {
            "shot_index": shot_index,
            "location_id": location_id,
            "anchor_source": anchor_source,
            "first_frame_path": first_frame_path,
        },
    )


def emit_lipsync(
    *,
    shot_index: int,
    lipsync_provider: str,
    status: str,
    voice_timbre_warning: bool,
    estimated_usd: float = 0.0,
) -> None:
    emit_event(
        "lipsync",
        {
            "shot_index": shot_index,
            "lipsync_provider": lipsync_provider,
            "status": status,
            "voice_timbre_warning": bool(voice_timbre_warning),
            "estimated_usd": round(float(estimated_usd), 6),
        },
    )


def emit_spend_gate(
    *,
    shot_index: int | None,
    estimated_usd: float,
    spent_so_far_usd: float,
    cap_usd: float,
    decision: str,
    kind: str | None = None,
) -> None:
    emit_event(
        "spend_gate",
        {
            "shot_index": shot_index,
            "kind": kind,
            "estimated_usd": round(float(estimated_usd), 6),
            "spent_so_far_usd": round(float(spent_so_far_usd), 6),
            "cap_usd": round(float(cap_usd), 4),
            "decision": decision,
        },
    )


def emit_graph_node(
    *,
    graph: str,
    node: str,
    status: str,
    phase: str | None = None,
    thread_id: str | None = None,
    detail: dict[str, Any] | None = None,
) -> None:
    """Emit an additive LangGraph / pipeline node transition event (never raises)."""
    try:
        payload: dict[str, Any] = {
            "graph": graph,
            "node": node,
            "status": status,
        }
        if phase is not None:
            payload["phase"] = phase
        if thread_id is not None:
            payload["thread_id"] = thread_id
        if detail:
            payload["detail"] = redact_value(detail)
        emit_event("graph_node", payload)
    except Exception:
        return


def _summarize_events(events: list[dict[str, Any]]) -> dict[str, Any]:
    cache_hits = 0
    colab_calls = 0
    openrouter_calls = 0
    runpod_calls = 0
    gtts_calls = 0
    musetalk_calls = 0
    graph_nodes_seen: set[str] = set()
    errors = 0
    total_usd = 0.0
    for ev in events:
        etype = ev.get("event_type")
        if etype == "route_decision":
            backend = str(ev.get("chosen_backend") or "")
            reason = str(ev.get("reason") or "")
            if backend == "cache" or reason == "cache_hit":
                cache_hits += 1
            elif backend == "colab_hub":
                colab_calls += 1
            elif backend == "openrouter":
                openrouter_calls += 1
            elif backend == "runpod":
                runpod_calls += 1
            elif backend == "gtts":
                gtts_calls += 1
            elif backend == "musetalk":
                musetalk_calls += 1
        elif etype == "graph_node":
            node_name = str(ev.get("node") or "").strip()
            if node_name:
                graph_nodes_seen.add(node_name)
            if ev.get("status") == "error":
                errors += 1
        elif etype == "model_io":
            if ev.get("provider") == "runpod":
                runpod_calls += 1
            if ev.get("status") in ("error", "timeout"):
                errors += 1
            cost = ev.get("estimated_usd")
            if isinstance(cost, (int, float)):
                total_usd += float(cost)
    return {
        "event_count": len(events),
        "cache_hits": cache_hits,
        "colab_calls": colab_calls,
        "openrouter_calls": openrouter_calls,
        "runpod_calls": runpod_calls,
        "gtts_calls": gtts_calls,
        "musetalk_calls": musetalk_calls,
        "graph_nodes_seen": len(graph_nodes_seen),
        "errors": errors,
        "total_estimated_usd": round(total_usd, 6),
    }


def _read_events_file(path: Path) -> list[dict[str, Any]]:
    events: list[dict[str, Any]] = []
    if not path.is_file():
        return events
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        raw = line.strip()
        if not raw:
            continue
        try:
            events.append(json.loads(raw))
        except json.JSONDecodeError:
            continue
    return events


def find_trace_file(run_id: str) -> Path | None:
    root = get_trace_root()
    if not root.is_dir():
        return None
    safe_run = _sanitize_segment(run_id)
    for pipe_dir in sorted(root.iterdir()):
        if not pipe_dir.is_dir():
            continue
        candidate = pipe_dir / safe_run / "events.jsonl"
        if candidate.is_file():
            return candidate
    return None


def load_run_trace(run_id: str, *, event_type: str | None = None) -> dict[str, Any] | None:
    path = find_trace_file(run_id)
    if path is None:
        return None
    all_events = _read_events_file(path)
    summary = _summarize_events(all_events)
    start_ev = next((e for e in all_events if e.get("event_type") == "run_start"), {})
    end_ev = next((e for e in reversed(all_events) if e.get("event_type") == "run_end"), {})
    filtered = [e for e in all_events if e.get("event_type") == event_type] if event_type else all_events
    return {
        "run_id": start_ev.get("run_id") or run_id,
        "pipeline": start_ev.get("pipeline") or path.parents[1].name,
        "channel": start_ev.get("channel"),
        "universe_id": start_ev.get("universe_id"),
        "status": end_ev.get("status") or ("running" if start_ev else "unknown"),
        "duration_ms": end_ev.get("duration_ms"),
        "summary": summary,
        "events": filtered,
        "trace_path": str(path),
    }


def list_run_traces(*, limit: int = 50, channel: str | None = None) -> list[dict[str, Any]]:
    root = get_trace_root()
    if not root.is_dir():
        return []
    want_channel = channel.strip().upper() if channel and channel.strip() else None
    candidates: list[tuple[float, Path]] = []
    for pipe_dir in root.iterdir():
        if not pipe_dir.is_dir():
            continue
        for run_dir in pipe_dir.iterdir():
            ev_path = run_dir / "events.jsonl"
            if ev_path.is_file():
                try:
                    candidates.append((ev_path.stat().st_mtime, ev_path))
                except OSError:
                    continue
    candidates.sort(key=lambda item: item[0], reverse=True)
    out: list[dict[str, Any]] = []
    for mtime, ev_path in candidates:
        events = _read_events_file(ev_path)
        start_ev = next((e for e in events if e.get("event_type") == "run_start"), {})
        end_ev = next((e for e in reversed(events) if e.get("event_type") == "run_end"), {})
        row_channel = start_ev.get("channel")
        if want_channel and (not row_channel or str(row_channel).strip().upper() != want_channel):
            continue
        out.append(
            {
                "run_id": start_ev.get("run_id") or ev_path.parent.name,
                "pipeline": start_ev.get("pipeline") or ev_path.parents[1].name,
                "channel": row_channel,
                "universe_id": start_ev.get("universe_id"),
                "started_at": start_ev.get("ts"),
                "updated_at": datetime.fromtimestamp(mtime, tz=timezone.utc).isoformat(),
                "status": end_ev.get("status") or "running",
                "summary": _summarize_events(events),
            }
        )
        if len(out) >= max(1, int(limit)):
            break
    return out


@contextmanager
def bind_run_trace(
    run_id: str | None = None,
    *,
    pipeline: str,
    channel: str | None = None,
    universe_id: str | None = None,
    config_snapshot: dict[str, Any] | None = None,
) -> Iterator[ActiveRunTrace]:
    """Bind a run trace for the current context. Safe to nest (reuses outer trace)."""
    existing = _ACTIVE_TRACE.get()
    if existing is not None and (not run_id or existing.run_id == run_id):
        yield existing
        return

    resolved_id = (run_id or os.getenv("CLAWUPLOAD_RUN_ID") or "").strip() or str(uuid.uuid4())
    trace = ActiveRunTrace(
        run_id=resolved_id,
        pipeline=pipeline,
        channel=channel,
        universe_id=universe_id,
        trace_dir=get_trace_root(),
    )
    token = _ACTIVE_TRACE.set(trace)
    emit_event(
        "run_start",
        {
            "channel": channel,
            "universe_id": universe_id,
            "config": redact_value(config_snapshot or {}),
        },
    )
    status = "completed"
    err_msg: str | None = None
    try:
        yield trace
    except Exception as exc:
        status = "failed"
        err_msg = redact_text(str(exc))[:500]
        raise
    finally:
        duration_ms = int((time.monotonic() - trace.started_monotonic) * 1000)
        summary = _summarize_events(_read_events_file(trace.events_path))
        emit_event(
            "run_end",
            {
                "status": status,
                "duration_ms": duration_ms,
                "error": err_msg,
                "summary": summary,
            },
        )
        _ACTIVE_TRACE.reset(token)
