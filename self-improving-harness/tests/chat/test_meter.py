"""The meter alone: what a turn is counted as, and what /usage totals."""

import json
from io import StringIO
from pathlib import Path

import pytest
from rich.console import Console

from harness.agent.session import Step
from harness.chat.meter import Meter, TurnReport
from harness.metering.pricing import Price
from harness.trace.writer import TraceWriter


def make(tmp_path: Path) -> tuple[Meter, Path, StringIO]:
    out = StringIO()
    console = Console(file=out, width=200, color_system=None)
    path = tmp_path / "trace.jsonl"
    return Meter(console, TraceWriter(path, []), None, None), path, out


def turn_records(path: Path) -> list[dict]:
    lines = path.read_text("utf-8").splitlines()
    return [r["data"] for r in map(json.loads, lines) if r["kind"] == "turn"]


def plan(done: int) -> Step:
    args = {"understanding": "u", "steps": ["a", "b", "c", "d"], "done": done}
    return Step("tool_call", "plan", args)


def test_open_steps_come_from_the_first_valid_plan_of_each_turn(
    tmp_path: Path,
) -> None:
    meter, path, _ = make(tmp_path)

    for done in (1, 3):
        meter.start()
        meter.estimate(plan(done))
        meter.estimate(plan(4))  # all done: no valid plan
        meter.report(1.0)

    assert [t["open_steps"] for t in turn_records(path)] == [3, 1]


def test_an_error_step_makes_the_turn_failed_and_a_new_turn_starts_clean(
    tmp_path: Path,
) -> None:
    meter, path, _ = make(tmp_path)

    meter.start()
    meter.note(Step("error", "", {"message": "ValueError: odd"}))
    meter.report(1.0)
    meter.start()
    meter.report(1.0)
    meter.start()
    meter.report(1.0, "interrupted")

    assert [t["status"] for t in turn_records(path)] == [
        "failed",
        "done",
        "interrupted",
    ]


def test_the_totals_count_every_turn(tmp_path: Path) -> None:
    meter, _, out = make(tmp_path)
    used = Step("usage", "", {"prompt": 10, "output": 2, "cached": 0})

    for _ in range(2):
        meter.start()
        meter.note(used)
        meter.report(1.0)
    meter.show_totals()

    assert "session: 2 turns · 2 calls · 20 in / 4 out" in out.getvalue()


def searched(*queries: str) -> Step:
    return Step("tool_result", "web_search", {"results": [], "searches": list(queries)})


def test_searches_are_counted_per_turn_and_traced_even_when_zero(
    tmp_path: Path,
) -> None:
    meter, path, out = make(tmp_path)

    meter.start()
    meter.note(searched("a", "b", "c"))
    meter.note(searched("d"))
    meter.note(Step("tool_result", "web_search", {"error": "limit"}))
    meter.note(Step("tool_result", "bash", {"searches": ["x"]}))
    meter.report(1.0)
    meter.start()
    meter.report(1.0)

    assert [t["searches"] for t in turn_records(path)] == [4, 0]
    lines = out.getvalue().splitlines()
    assert lines[0].endswith(" · 4 searches")
    assert "search" not in lines[1]


def test_the_totals_show_searches_only_when_there_were_some(tmp_path: Path) -> None:
    meter, _, out = make(tmp_path)
    meter.start()
    meter.report(1.0)
    meter.show_totals()
    assert "search" not in out.getvalue().splitlines()[-1]

    meter.start()
    meter.note(searched("a"))
    meter.report(1.0)
    meter.start()
    meter.note(searched("b", "c"))
    meter.report(1.0)
    meter.show_totals()

    assert out.getvalue().splitlines()[-1].endswith(" · 3 searches")


def test_a_malformed_search_result_counts_nothing(tmp_path: Path) -> None:
    meter, path, _ = make(tmp_path)

    meter.start()
    meter.note(Step("tool_result", "web_search", {"searches": "abc"}))
    meter.report(1.0)

    assert turn_records(path)[0]["searches"] == 0


@pytest.mark.parametrize(
    ("message", "status"),
    [
        (None, "done"),
        ("LlmCallsLimitExceededError: 30", "limit"),
        ("ValueError: odd", "failed"),
    ],
)
def test_report_returns_the_cost_and_how_the_turn_went(
    tmp_path: Path, message: str | None, status: str
) -> None:
    console = Console(file=StringIO())
    trace = TraceWriter(tmp_path / "trace.jsonl", [])
    meter = Meter(console, trace, Price(prompt=1.0, completion=2.0, cache_read=0), None)

    meter.start()
    meter.note(Step("usage", "", {"prompt": 10, "output": 2, "cached": 0}))
    if message:
        meter.note(Step("error", "", {"message": message}))

    assert meter.report(1.0) == TurnReport(14.0, status)
