"""The chat session, as the one that works on a goal."""

from harness.agent.session import ChatSession
from harness.goal.model import Proposal, Question, Round
from harness.goal.ports import Watch
from harness.sandbox.container import ExecResult


class SessionWorker:
    def __init__(self, session: ChatSession, watch: Watch) -> None:
        self._session = session
        self._watch = watch

    def adopt(self, proposal: Proposal) -> None:
        self._session.adopt_plan(proposal.understanding, list(proposal.steps))

    async def work(self, message: str) -> Round:
        self._session.start_asking()
        try:
            turn = await self._watch(self._session.send(message))
        finally:
            asked = self._session.take_question()
        question = Question(asked.reason, asked.new_check) if asked else None
        return Round(turn.cost, turn.error, question)

    async def run(self, command: str, timeout_s: float) -> ExecResult:
        return await self._session.run_command(command, timeout_s)
