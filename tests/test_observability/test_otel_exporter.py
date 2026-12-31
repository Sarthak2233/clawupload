"""TDD tests for opt-in OpenTelemetry exporter adapter inside run_trace.py."""

from __future__ import annotations

from unittest.mock import MagicMock, patch


def test_otel_adapter_is_noop_when_env_unset(tmp_path, monkeypatch):
    from services.observability.run_trace import bind_run_trace, emit_model_io

    monkeypatch.setenv("CLAWUPLOAD_TRACE_DIR", str(tmp_path / "traces"))
    monkeypatch.delenv("CLAWUPLOAD_OTEL_ENDPOINT", raising=False)

    with bind_run_trace("otel-off-1", pipeline="shorts", channel="MAIN"):
        emit_model_io(provider="openrouter", model="m1", prompt="hi", status="ok")

    assert (tmp_path / "traces" / "shorts" / "otel-off-1" / "events.jsonl").is_file()


def test_otel_adapter_mirrors_model_io_with_genai_attributes_and_keeps_jsonl(tmp_path, monkeypatch):
    from services.observability import run_trace

    monkeypatch.setenv("CLAWUPLOAD_TRACE_DIR", str(tmp_path / "traces"))
    monkeypatch.setenv("CLAWUPLOAD_OTEL_ENDPOINT", "http://localhost:4318/v1/traces")

    fake_span = MagicMock()
    fake_cm = MagicMock()
    fake_cm.__enter__.return_value = fake_span
    fake_cm.__exit__.return_value = False
    fake_tracer = MagicMock()
    fake_tracer.start_as_current_span.return_value = fake_cm

    with patch.object(run_trace, "_get_otel_tracer", return_value=fake_tracer):
        with run_trace.bind_run_trace("otel-on-1", pipeline="movie", channel="MAIN"):
            run_trace.emit_model_io(
                provider="openrouter",
                model="thinkingmachines/inkling-2-mini",
                prompt="check frame",
                tokens_in=120,
                tokens_out=30,
                estimated_usd=0.001,
                status="ok",
            )

    # JSONL stays primary
    assert (tmp_path / "traces" / "movie" / "otel-on-1" / "events.jsonl").is_file()
    # Span mirrored with gen_ai.* semantic attributes
    attrs = fake_span.set_attribute.call_args_list
    attr_map = {c.args[0]: c.args[1] for c in attrs}
    assert attr_map.get("gen_ai.system") == "openrouter"
    assert attr_map.get("gen_ai.request.model") == "thinkingmachines/inkling-2-mini"
    assert attr_map.get("gen_ai.usage.input_tokens") == 120
    assert attr_map.get("gen_ai.usage.output_tokens") == 30
