from pathlib import Path

from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor

from refund_core.tracing import AGENT_NAME, JsonlSpanExporter, read_spans


def test_span_round_trip(tmp_path: Path) -> None:
    trace_file = tmp_path / "trace.jsonl"
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(JsonlSpanExporter(trace_file)))

    with provider.get_tracer("test").start_as_current_span("invoke_agent") as span:
        span.set_attribute(AGENT_NAME, "triage")

    spans = read_spans(trace_file)
    assert spans == [{"name": "invoke_agent", "attributes": {AGENT_NAME: "triage"}}]
    assert read_spans(tmp_path / "missing.jsonl") == []
