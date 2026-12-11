"""A whole chat with ``/goal``: fake sessions, no model, no Docker."""

import asyncio
import signal
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from pathlib import Path

import pytest

from harness.agent.planning import LookSession
from harness.agent.session import Step
from harness.chat.goal.command import goal_command
from harness.tools.propose.tool import ProposalState, Proposed
from harness.workspace.snapshot import SessionCopy
from tests.chat.fakes import FakeChat, FakeSessions, chat_with


class FakeLook:
    """``open_look``: its session proposes a plan as soon as it is asked."""

    def __init__(self) -> None:
        self.proposals = ProposalState()
        self.opened = self.closed = 0

    async def send(self, message: str) -> AsyncGenerator[Step]:
        self.proposals.record(
            Proposed("A test fails.", ("fix it",), "pytest -q", "in a.py")
        )
        yield Step("text", "", {"text": "I have a plan."})

    @asynccontextmanager
    async def __call__(self, copy: SessionCopy) -> AsyncGenerator[LookSession]:
        self.opened += 1
        try:
            yield LookSession(self, self.proposals)  # pyrefly: ignore
        finally:
            self.closed += 1


def test_a_goal_runs_to_done(source: Path, folder: Path) -> None:
    sessions = FakeSessions(source, folder, exits=[1, 0])
    look = FakeLook()

    out, _ = chat_with(
        sessions, "/goal make it work", "y", extra_commands=[goal_command(look, True)]
    )

    for said in ("─ check ─", "round 1", "check passed", "goal done: 1 round,"):
        assert said in out
    asked = out.split("approve?")[0]
    assert asked.count("pytest -q") == 1 and "in a.py" in asked  # the findings
    (sent,) = sessions.opened[0].sent
    assert "make it work" in sent
    assert look.closed == look.opened == 1


def test_goal_without_text_shows_how_to_use_it(source: Path, folder: Path) -> None:
    sessions = FakeSessions(source, folder)
    look = FakeLook()

    out, _ = chat_with(sessions, "/goal", extra_commands=[goal_command(look, True)])

    assert "/goal <text>" in out
    assert look.opened == 0


@pytest.mark.parametrize(
    "end", ["n", KeyboardInterrupt(), EOFError()], ids=["no", "ctrl-c", "eof"]
)
def test_cancelling_at_the_plan_leaves_a_working_chat(
    source: Path, folder: Path, end: object
) -> None:
    sessions = FakeSessions(source, folder)
    look = FakeLook()

    out, _ = chat_with(
        sessions, "/goal x", end, "hello", extra_commands=[goal_command(look, True)]
    )

    assert "goal cancelled: the plan was not approved" in out
    assert sessions.opened[0].sent == ["hello"]
    assert look.closed == look.opened == 1


def test_ctrl_c_during_a_round_ends_the_whole_goal(source: Path, folder: Path) -> None:
    async def press(chat: FakeChat, message: str) -> None:
        if message != "next":
            (chat.copy.work / "a.txt").write_bytes(b"two\n")
            signal.raise_signal(signal.SIGINT)
            await asyncio.sleep(10)

    sessions = FakeSessions(source, folder, press, exits=[1])

    out, _ = chat_with(
        sessions,
        "/goal x",
        "y",
        "next",
        extra_commands=[goal_command(FakeLook(), True)],
    )

    # No numbers: the interrupted goal did not hand any back.
    assert "sih: goal cancelled: interrupted\n" in out
    assert "1 files changed - /diff, /apply" in out
    assert len(sessions.opened[0].sent) == 2  # one round, then "next"
    assert "reply to next" in out
    assert signal.getsignal(signal.SIGINT) is signal.default_int_handler


def test_changed_tests_are_flagged(source: Path, folder: Path) -> None:
    async def write_a_test(chat: FakeChat, message: str) -> None:
        (chat.copy.work / "tests").mkdir()
        (chat.copy.work / "tests" / "test_a.py").write_bytes(b"x\n")

    sessions = FakeSessions(source, folder, write_a_test, exits=[1, 0])

    out, _ = chat_with(
        sessions, "/goal x", "y", extra_commands=[goal_command(FakeLook(), True)]
    )

    assert "test files changed: tests/test_a.py - read the diff before /apply" in out
    assert "1 files changed - /diff, /apply" in out


def test_help_lists_goal(source: Path, folder: Path) -> None:
    out, _ = chat_with(
        FakeSessions(source, folder),
        "/help",
        extra_commands=[goal_command(FakeLook(), True)],
    )

    assert "/goal" in out


def test_the_plan_comes_with_an_estimate(source: Path, folder: Path) -> None:
    _, script = chat_with(
        FakeSessions(source, folder),
        "/goal x",
        "n",
        extra_commands=[goal_command(FakeLook(), True)],
    )

    assert "estimate:" in script.seen[1]  # on screen at the approve question


def test_an_unexpected_error_fails_the_goal_and_the_chat_goes_on(
    source: Path, folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail(*args: object) -> None:
        raise OSError("disk full")

    monkeypatch.setattr(FakeChat, "adopt_plan", fail)
    sessions = FakeSessions(source, folder, exits=[1])

    out, _ = chat_with(
        sessions,
        "/goal x",
        "y",
        "hello",
        extra_commands=[goal_command(FakeLook(), True)],
    )

    assert "goal failed: OSError: disk full" in out
    assert sessions.opened[0].sent == ["hello"]
