"""What goal mode needs from the outside."""

from collections.abc import AsyncGenerator, Awaitable, Callable, Sequence
from typing import Protocol

from harness.agent.session import Step
from harness.goal.model import (
    Answer,
    CheckResult,
    Decision,
    Planned,
    Progress,
    Proposal,
    Question,
    Round,
    Turn,
)
from harness.sandbox.container import ExecResult


class Planner(Protocol):
    async def propose(self, goal: str, comment: str | None = None) -> Planned: ...

    async def close(self) -> None:
        """Safe to call twice."""
        ...


class Worker(Protocol):
    def adopt(self, proposal: Proposal) -> None: ...

    async def work(self, message: str) -> Round: ...

    async def run(self, command: str, timeout_s: float) -> ExecResult: ...


class Check(Protocol):
    description: str

    async def run(self, worker: Worker) -> CheckResult: ...


class Approver(Protocol):
    def review(
        self, goal: str, proposal: Proposal, limits: Sequence[str]
    ) -> Decision: ...

    def start_anyway(self) -> bool:
        """The check passes before any work. Go on?"""
        ...

    def answer(self, question: Question) -> Answer: ...


class Limit(Protocol):
    def describe(self) -> str: ...

    def reached(self, progress: Progress) -> str | None:
        """Why the goal must stop, or None."""
        ...


class Reporter(Protocol):
    def event(self, kind: str, data: dict) -> None: ...


# Shows the steps of one turn as they come.
Watch = Callable[[AsyncGenerator[Step]], Awaitable[Turn]]
