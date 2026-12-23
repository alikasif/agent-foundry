from pathlib import Path

from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor

from refund_core.tracing import (
    AGENT_NAME,
    JsonlSpanExporter,
    read_spans,
    trace_globally_to,
)


def test_span_round_trip(tmp_path: Path) -> None:
    trace_file = tmp_path / "trace.jsonl"
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(JsonlSpanExporter(trace_file)))

    with provider.get_tracer("test").start_as_current_span("invoke_agent") as span:
        span.set_attribute(AGENT_NAME, "triage")

    spans = read_spans(trace_file)
    assert spans == [{"name": "invoke_agent", "attributes": {AGENT_NAME: "triage"}}]
    assert read_spans(tmp_path / "missing.jsonl") == []


def test_global_provider_follows_each_new_trace_file(tmp_path: Path) -> None:
    first, second = tmp_path / "first.jsonl", tmp_path / "second.jsonl"
    for path in (first, second):
        trace_globally_to(path)
        with trace.get_tracer("test").start_as_current_span("invoke_agent"):
            pass

    assert len(read_spans(first)) == 1
    assert len(read_spans(second)) == 1
