"""Stand-ins for everything the goal runner talks to."""

import asyncio
from collections.abc import Sequence
from typing import Any

from harness.goal.checks.registry import build_check
from harness.goal.model import (
    Answer,
    Approve,
    Decision,
    Outcome,
    Planned,
    Proposal,
    Question,
    Round,
)
from harness.goal.runner import GoalRunner
from harness.sandbox.container import ExecResult

PROPOSAL = Proposal("A test fails.", ("read the test", "fix the code"), "pytest -q")


class FakePlanner:
    def __init__(self, *planned: Planned) -> None:
        self.planned = list(planned) or [Planned(PROPOSAL, 0.0)]
        self.comments: list[str | None] = []
        self.closed = False

    async def propose(self, goal: str, comment: str | None = None) -> Planned:
        self.comments.append(comment)
        return self.planned.pop(0)

    async def close(self) -> None:
        self.closed = True


class FakeWorker:
    """By default the check fails, one round is worked, and the check passes."""

    def __init__(
        self,
        rounds: Sequence[Round] = (Round(0.0),),
        exits: Sequence[int] = (1, 0),
    ) -> None:
        self.rounds = list(rounds)
        self.exits = list(exits)
        self.adopted: Proposal | None = None
        self.messages: list[str] = []
        self.commands: list[str] = []

    def adopt(self, proposal: Proposal) -> None:
        self.adopted = proposal

    async def work(self, message: str) -> Round:
        self.messages.append(message)
        return self.rounds.pop(0)

    async def run(self, command: str, timeout_s: float) -> ExecResult:
        self.commands.append(command)
        return ExecResult("out", exit_code=self.exits.pop(0))


class FakeApprover:
    def __init__(
        self,
        decisions: Sequence[Decision] = (Approve(),),
        answers: Sequence[Answer] = (),
        start: bool = True,
    ) -> None:
        self.decisions = list(decisions)
        self.answers = list(answers)
        self.start = start

    def review(self, goal: str, proposal: Proposal, limits: Sequence[str]) -> Decision:
        return self.decisions.pop(0)

    def start_anyway(self) -> bool:
        return self.start

    def answer(self, question: Question) -> Answer:
        return self.answers.pop(0)


class Events(list[tuple[str, dict]]):
    def event(self, kind: str, data: dict) -> None:
        self.append((kind, data))

    def kinds(self) -> list[str]:
        return [kind for kind, _ in self]


def run_goal(**parts) -> Outcome:
    defaults: dict[str, Any] = {
        "planner": FakePlanner(),
        "worker": FakeWorker(),
        "approver": FakeApprover(),
        "reporter": Events(),
        "limits": [],
        "make_check": build_check,
    }
    return asyncio.run(GoalRunner(**(defaults | parts)).run("fix the bug"))
