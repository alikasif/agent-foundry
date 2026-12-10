"""The chat session as a goal's worker, with a fake session and watch."""

import asyncio
from collections.abc import AsyncGenerator

import pytest

from harness.agent.session import Step
from harness.goal.model import Question, Round, Turn
from harness.goal.worker import SessionWorker
from harness.sandbox.container import ExecResult
from harness.tools.ask.tool import Asked
from tests.goal.fakes import PROPOSAL


class FakeSession:
    def __init__(self, asked: Asked | None = None) -> None:
        self.asked = asked
        self.done: list[tuple] = []

    def adopt_plan(self, understanding: str, steps: list[str]) -> None:
        self.done.append(("adopt", understanding, steps))

    def start_asking(self) -> None:
        self.done.append(("start",))

    async def send(self, message: str) -> AsyncGenerator[Step]:
        self.done.append(("send", message))
        yield Step("text", "", {"text": "ok"})

    def take_question(self) -> Asked | None:
        self.done.append(("take",))
        return self.asked

    async def run_command(self, command: str, timeout_s: float) -> ExecResult:
        self.done.append(("run", command, timeout_s))
        return ExecResult("ok", exit_code=0)


async def watch(steps: AsyncGenerator[Step]) -> Turn:
    async for _ in steps:
        pass
    return Turn(0.5, "boom")


def test_a_round_returns_cost_error_and_question() -> None:
    session = FakeSession(Asked("the check is wrong", "make test"))
    worker = SessionWorker(session, watch)  # pyrefly: ignore

    result = asyncio.run(worker.work("fix it"))

    assert result == Round(0.5, "boom", Question("the check is wrong", "make test"))
    assert session.done == [("start",), ("send", "fix it"), ("take",)]


def test_asking_stops_even_if_the_turn_is_cancelled() -> None:
    async def cancelled(steps: AsyncGenerator[Step]) -> Turn:
        raise asyncio.CancelledError

    session = FakeSession()
    worker = SessionWorker(session, cancelled)  # pyrefly: ignore

    with pytest.raises(asyncio.CancelledError):
        asyncio.run(worker.work("fix it"))

    assert session.done == [("start",), ("take",)]


def test_adopt_and_run_go_to_the_session() -> None:
    session = FakeSession()
    worker = SessionWorker(session, watch)  # pyrefly: ignore

    worker.adopt(PROPOSAL)
    result = asyncio.run(worker.run("pytest -q", 600))

    assert result == ExecResult("ok", exit_code=0)
    assert session.done == [
        ("adopt", "A test fails.", ["read the test", "fix the code"]),
        ("run", "pytest -q", 600),
    ]
