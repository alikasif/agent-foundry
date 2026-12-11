"""A planner that looks at the project in a read-only sandbox."""

from collections.abc import Callable
from contextlib import AbstractAsyncContextManager, AsyncExitStack

from harness.agent.planning import LookSession
from harness.goal.model import Planned, Proposal
from harness.goal.ports import Watch


class SandboxPlanner:
    def __init__(
        self,
        open_look: Callable[[], AbstractAsyncContextManager[LookSession]],
        watch: Watch,
    ) -> None:
        self._open_look = open_look
        self._watch = watch
        self._opened = AsyncExitStack()  # closing it twice is harmless
        self._look: LookSession | None = None

    async def propose(self, goal: str, comment: str | None = None) -> Planned:
        if self._look is None:
            self._look = await self._opened.enter_async_context(self._open_look())
        if comment is None:
            message = f"Plan how to reach this goal: {goal}"
        else:
            message = f"The user wants the plan changed: {comment}. Call propose again."
        turn = await self._watch(self._look.session.send(message))
        found = self._look.proposals.take()
        if found is None:
            return Planned(None, turn.cost, turn.error or "the agent proposed no plan")
        proposal = Proposal(
            found.understanding, found.steps, found.check, found.findings
        )
        return Planned(proposal, turn.cost)

    async def close(self) -> None:
        await self._opened.aclose()
