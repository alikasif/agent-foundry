from functools import partial
from io import StringIO
from pathlib import Path
from types import SimpleNamespace

from rich.console import Console

from harness.chat.goal.screen import GoalScreen
from harness.chat.render import say
from harness.trace.writer import TraceWriter


def test_a_check_command_is_printed_literally_on_one_line(tmp_path: Path) -> None:
    out = StringIO()
    console = Console(file=out, width=200, color_system=None)
    context = SimpleNamespace(
        trace=TraceWriter(tmp_path / "trace.jsonl", []), say=partial(say, console)
    )
    data = {"command": "echo [bold]\nsih: done", "passed": False, "exit_code": 1}

    GoalScreen(context).event("check", data)  # pyrefly: ignore

    assert out.getvalue() == "sih: check failed (exit 1): echo [bold]\\x0asih: done\n"
