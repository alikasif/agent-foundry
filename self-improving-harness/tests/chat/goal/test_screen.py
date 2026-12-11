from functools import partial
from io import StringIO
from pathlib import Path
from types import SimpleNamespace

from rich.console import Console

from harness.chat.goal.screen import GoalScreen
from harness.chat.render import say
from harness.trace.writer import TraceWriter


def shown(tmp_path: Path, kind: str, data: dict) -> str:
    out = StringIO()
    console = Console(file=out, width=200, color_system=None)
    context = SimpleNamespace(
        trace=TraceWriter(tmp_path / "trace.jsonl", []), say=partial(say, console)
    )
    GoalScreen(context).event(kind, data)  # pyrefly: ignore
    return out.getvalue()


def check(**data: object) -> dict:
    ran = {"command": "t", "passed": False, "exit_code": 1}
    return ran | {"timed_out": False, "before": False} | data


def test_a_check_command_is_printed_literally_on_one_line(tmp_path: Path) -> None:
    out = shown(tmp_path, "check", check(command="echo [bold]\nsih: done"))

    assert out == "sih: check failed (exit 1): echo [bold]\\x0asih: done\n"


def test_a_check_that_timed_out_says_so(tmp_path: Path) -> None:
    out = shown(tmp_path, "check", check(exit_code=None, timed_out=True))

    assert "check failed (timed out after 600 s)" in out


def test_the_run_before_any_work_does_not_read_like_a_failure(tmp_path: Path) -> None:
    failing = shown(tmp_path, "check", check(before=True))
    passing = shown(tmp_path, "check", check(before=True, passed=True, exit_code=0))

    assert "the check fails now, before any work (exit 1) - as expected" in failing
    assert "the check already passes, before any work" in passing
