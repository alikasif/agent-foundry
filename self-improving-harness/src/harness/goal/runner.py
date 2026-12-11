"""Plan, get approval, then work in rounds until the check passes."""

import time
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import replace

from harness.goal.messages import failed_message, first_message, resumed_message
from harness.goal.model import (
    Answer,
    Approve,
    Cancel,
    CheckResult,
    NewCheck,
    Outcome,
    Planned,
    Progress,
    Proposal,
    Question,
    Resume,
    Revise,
    Status,
)
from harness.goal.ports import Approver, Check, Limit, Planner, Reporter, Worker
from harness.sandbox.channel import finish
from harness.sandbox.container import SandboxError


class GoalRunner:
    def __init__(
        self,
        planner: Planner,
        worker: Worker,
        approver: Approver,
        reporter: Reporter,
        limits: Sequence[Limit],
        make_check: Callable[[str], Check],
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._planner = planner
        self._worker = worker
        self._approver = approver
        self._reporter = reporter
        self._limits = limits
        self._make_check = make_check
        self._clock = clock

    async def run(self, goal: str) -> Outcome:
        self._progress = Progress()
        try:  # outside the finally, so a failed close is caught too
            try:
                approved = await self._approve(goal)
                if isinstance(approved, Outcome):
                    return approved
                await finish(self._planner.close())  # not needed while working
                return await self._work(goal, approved)
            finally:
                await finish(self._planner.close())
        except SandboxError as error:
            return self._end(Status.FAILED, str(error))

    async def _approve(self, goal: str) -> Proposal | Outcome:
        """Go back and forth with the user until they approve a plan, or give up."""
        planned = await self._propose(goal)
        if not (proposal := planned.proposal):
            return self._end(Status.FAILED, planned.reason)
        while True:
            limits = [limit.describe() for limit in self._limits]
            match self._approver.review(goal, proposal, limits):
                case Cancel():
                    return self._end(Status.CANCELLED, "the plan was not approved")
                case NewCheck(command):
                    proposal = replace(proposal, check=command)
                case Revise(comment):
                    if why := self._limit_reached():
                        return self._end(Status.LIMIT, why)
                    revised = await self._propose(goal, comment)
                    if revised.proposal:
                        proposal = revised.proposal
                    else:
                        data = {"reason": revised.reason}
                        self._reporter.event("no_new_proposal", data)
                case Approve() if not proposal.check.strip():
                    self._reporter.event("needs_check", {})
                case Approve():
                    self._reporter.event("approved", {"check": proposal.check})
                    return proposal

    async def _work(self, goal: str, proposal: Proposal) -> Outcome:
        """Work in rounds until the check passes or a limit is reached."""
        check = self._make_check(proposal.check)
        before = await self._run_check(check, before=True)
        if before.passed and not self._approver.start_anyway():
            return self._end(Status.CANCELLED, "the check already passes")
        self._worker.adopt(proposal)
        message = first_message(goal, proposal)
        while not (why := self._limit_reached()):
            self._progress.rounds += 1
            number = self._progress.rounds
            self._reporter.event("round", {"number": number, "message": message})
            result = await self._timed(self._worker.work(message))
            self._progress.charge(result.cost)
            if result.error:
                return self._end(Status.FAILED, result.error)
            if question := result.question:
                answer = self._approver.answer(question)
                self._record_answer(question, answer)
                if isinstance(answer, Cancel):
                    return self._end(Status.STOPPED, "you said no to the agent")
                if answer.accept_check and question.new_check:
                    check = self._make_check(question.new_check)
                message = resumed_message(check.description, answer)
                continue
            checked = await self._run_check(check)
            if checked.passed:
                return self._end(Status.DONE, "the check passes")
            message = failed_message(check.description, checked)
        return self._end(Status.LIMIT, why)

    async def _propose(self, goal: str, comment: str | None = None) -> Planned:
        asked = {} if comment is None else {"comment": comment}
        self._reporter.event("planning", {"goal": goal} | asked)
        planned = await self._timed(self._planner.propose(goal, comment))
        self._progress.charge(planned.cost)
        if proposal := planned.proposal:
            self._reporter.event(
                "proposal",
                {
                    "understanding": proposal.understanding,
                    "steps": list(proposal.steps),
                    "check": proposal.check,
                    "findings": proposal.findings,
                },
            )
        return planned

    def _record_answer(self, question: Question, answer: Answer) -> None:
        go_on = isinstance(answer, Resume)
        self._reporter.event(
            "answer",
            {
                "answer": "continue" if go_on else "stop",
                "new_check_accepted": bool(
                    go_on and answer.accept_check and question.new_check
                ),
                "comment": answer.comment if go_on else "",
            },
        )

    async def _run_check(self, check: Check, before: bool = False) -> CheckResult:
        result = await self._timed(check.run(self._worker))
        self._reporter.event(
            "check",
            {
                "command": check.description,
                "passed": result.passed,
                "exit_code": result.exit_code,
                "timed_out": result.timed_out,
                "before": before,  # the run before any work
            },
        )
        return result

    async def _timed[T](self, awaitable: Awaitable[T]) -> T:
        """Count the time against the goal. Waiting for the user is never timed."""
        start = self._clock()
        try:
            return await awaitable
        finally:
            self._progress.seconds += self._clock() - start

    def _limit_reached(self) -> str | None:
        reasons = (limit.reached(self._progress) for limit in self._limits)
        return next(filter(None, reasons), None)

    def _end(self, status: Status, detail: str) -> Outcome:
        return Outcome(status, detail, self._progress)
