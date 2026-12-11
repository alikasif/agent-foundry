"""The planner, with a fake look: no Docker, no model."""

import asyncio
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from harness.agent.planning import LookSession
from harness.agent.session import Step
from harness.goal.model import Planned, Proposal, Turn
from harness.goal.planning.planner import SandboxPlanner
from harness.tools.propose.tool import ProposalState, Proposed

PROPOSED = Proposed("A test fails.", ("fix it",), "pytest -q", "in calc.py")
PROPOSAL = Proposal("A test fails.", ("fix it",), "pytest -q", "in calc.py")
FREE = Turn(0.0)


class FakeSession:
    def __init__(self) -> None:
        self.messages: list[str] = []

    async def send(self, message: str) -> AsyncGenerator[Step]:
        self.messages.append(message)
        return
        yield


class FakeLook:
    """What ``open_look`` gives, and how often it was entered and left."""

    def __init__(self, *proposed: Proposed) -> None:
        self.session = FakeSession()
        self.proposals = ProposalState()
        for one in proposed:
            self.proposals.record(one)
        self.opened = self.closed = 0

    @asynccontextmanager
    async def open(self) -> AsyncGenerator[LookSession]:
        self.opened += 1
        try:
            yield LookSession(self.session, self.proposals)  # pyrefly: ignore
        finally:
            self.closed += 1


def planner(look: FakeLook, turn: Turn = FREE) -> SandboxPlanner:
    async def watch(steps: AsyncGenerator[Step]) -> Turn:
        async for _ in steps:
            pass
        return turn

    return SandboxPlanner(look.open, watch)


def test_a_proposal_comes_back_with_its_cost() -> None:
    look = FakeLook(PROPOSED)

    planned = asyncio.run(planner(look, Turn(0.5)).propose("fix the bug"))

    assert planned == Planned(PROPOSAL, 0.5)
    assert look.session.messages == ["Plan how to reach this goal: fix the bug"]


def test_no_proposal_gives_the_reason() -> None:
    silent = asyncio.run(planner(FakeLook(), Turn(0.0)).propose("x"))
    failed = asyncio.run(planner(FakeLook(), Turn(0.0, "boom")).propose("x"))

    assert silent == Planned(None, 0.0, "the agent proposed no plan")
    assert failed == Planned(None, 0.0, "boom")


def test_a_comment_goes_to_the_same_session() -> None:
    look = FakeLook(PROPOSED)
    made = planner(look)

    async def twice() -> None:
        await made.propose("fix the bug")
        look.proposals.record(PROPOSED)
        await made.propose("fix the bug", "smaller")

    asyncio.run(twice())

    assert look.opened == 1
    assert look.session.messages[1] == (
        "The user wants the plan changed: smaller. Call propose again."
    )


def test_close_is_safe_twice_and_before_any_proposal() -> None:
    unused, used = FakeLook(), FakeLook(PROPOSED)

    async def close_both() -> None:
        early = planner(unused)
        await early.close()
        late = planner(used)
        await late.propose("x")
        await late.close()
        await late.close()

    asyncio.run(close_both())

    assert (unused.opened, unused.closed) == (0, 0)
    assert (used.opened, used.closed) == (1, 1)
