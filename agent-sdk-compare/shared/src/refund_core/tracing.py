"""A tiny OpenTelemetry exporter so every SDK writes spans in the same format."""

import json
from collections.abc import Sequence
from pathlib import Path

from opentelemetry.sdk.trace import ReadableSpan
from opentelemetry.sdk.trace.export import SpanExporter, SpanExportResult

OPERATION = "gen_ai.operation.name"
AGENT_NAME = "gen_ai.agent.name"


class JsonlSpanExporter(SpanExporter):
    """Write each finished span as one JSON line: its name and attributes."""

    def __init__(self, path: Path) -> None:
        self._path = path

    def export(self, spans: Sequence[ReadableSpan]) -> SpanExportResult:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        with self._path.open("a", encoding="utf-8") as file:
            for span in spans:
                record = {"name": span.name, "attributes": dict(span.attributes or {})}
                file.write(json.dumps(record) + "\n")
        return SpanExportResult.SUCCESS


def read_spans(path: Path) -> list[dict[str, object]]:
    """All spans written so far; empty when nothing has been traced yet."""
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
