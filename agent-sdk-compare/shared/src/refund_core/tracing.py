"""A tiny OpenTelemetry exporter so every SDK writes spans in the same format."""

import json
from collections.abc import Sequence
from functools import cache
from pathlib import Path

from opentelemetry import trace
from opentelemetry.sdk.trace import ReadableSpan, TracerProvider
from opentelemetry.sdk.trace.export import (
    SimpleSpanProcessor,
    SpanExporter,
    SpanExportResult,
)

OPERATION = "gen_ai.operation.name"
AGENT_NAME = "gen_ai.agent.name"
SPAN_KIND = "openinference.span.kind"  # used where GenAI conventions are not


class JsonlSpanExporter(SpanExporter):
    """Write each finished span as one JSON line: its name and attributes."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def export(self, spans: Sequence[ReadableSpan]) -> SpanExportResult:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as file:
            for span in spans:
                record = {"name": span.name, "attributes": dict(span.attributes or {})}
                file.write(json.dumps(record) + "\n")
        return SpanExportResult.SUCCESS


def trace_globally_to(path: Path) -> None:
    """Send spans from the process-wide tracer provider to `path`.

    Some SDKs trace only through the global provider, which a process can set once,
    so one exporter is installed on first use and pointed at each new trace file.
    """
    _global_exporter().path = path


@cache
def _global_exporter() -> JsonlSpanExporter:
    exporter = JsonlSpanExporter(Path("spans.jsonl"))
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    trace.set_tracer_provider(provider)
    return exporter


def read_spans(path: Path) -> list[dict[str, object]]:
    """All spans written so far; empty when nothing has been traced yet."""
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
