"""A whole ``/goal`` over real sandboxes, with a scripted model."""

import subprocess
from io import StringIO
from pathlib import Path

import pytest
from rich.console import Console

from harness.agent.planning import open_look
from harness.agent.session import open_session
from harness.chat.goal.command import goal_command
from harness.chat.terminal import run_chat
from harness.trace.writer import TraceWriter
from tests.chat.fakes import Script
from tests.fakes import ScriptedLlm, call, planned, reply, text
from tests.test_end_to_end import BUGGY, FIXED, IMAGE, TEST

pytestmark = pytest.mark.docker


def _chat_containers() -> set[str]:
    command = ["docker", "ps", "-aq", "--filter", "label=sih=session"]
    listed = subprocess.run(command, capture_output=True, text=True, check=True)
    return set(listed.stdout.split())


def test_a_goal_is_planned_approved_and_reached(image: str, tmp_path: Path) -> None:
    source = tmp_path / "project"
    source.mkdir()
    (source / "calc.py").write_bytes(BUGGY)
    (source / "test_calc.py").write_bytes(TEST)
    fix = "sed -i 's/a - b/a + b/' calc.py"
    llm = ScriptedLlm(
        script=[
            # the look
            reply(call("bash", "l1", command="cat calc.py test_calc.py")),
            reply(
                call(
                    "propose",
                    "l2",
                    understanding="add subtracts",
                    steps=["fix add in calc.py"],
                    check="python -m pytest -q",
                )
            ),
            reply(text("proposed")),
            # round 1
            reply(planned("p1")),
            reply(call("bash", "c1", command=fix)),
            reply(text("fixed")),
        ]
    )
    sessions = tmp_path / "sessions"
    out = StringIO()
    goal = goal_command(
        lambda copy: open_look(llm, copy, network=False, image_dir=IMAGE),
        price_known=False,
    )
    before = _chat_containers()

    run_chat(
        lambda: open_session(
            llm, source, network=False, image_dir=IMAGE, sessions_dir=sessions
        ),
        Console(file=out, width=200, color_system=None),
        TraceWriter(tmp_path / "trace.jsonl", []),
        Script(out, ["/goal make the failing tests pass", "y"]),
        extra_commands=[goal],
    )

    screen = out.getvalue()
    assert "the check fails now, before any work (exit 1)" in screen, screen
    assert "goal done: 1 round," in screen, screen
    (fixed,) = sessions.glob("*/work/calc.py")  # kept: nothing was applied
    assert fixed.read_bytes() == FIXED
    assert (source / "calc.py").read_bytes() == BUGGY
    assert _chat_containers() <= before  # the user may have a chat of their own
