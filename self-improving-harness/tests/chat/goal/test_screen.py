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
    return {"command": "t", "passed": False, "exit_code": 1, "timed_out": False} | data


def test_a_check_command_is_printed_literally_on_one_line(tmp_path: Path) -> None:
    out = shown(tmp_path, "check", check(command="echo [bold]\nsih: done"))

    assert out == "sih: check failed (exit 1): echo [bold]\\x0asih: done\n"


def test_a_check_that_timed_out_says_so(tmp_path: Path) -> None:
    out = shown(tmp_path, "check", check(exit_code=None, timed_out=True))

    assert "check failed (timed out after 600 s)" in out
