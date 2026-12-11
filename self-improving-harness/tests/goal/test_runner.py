import asyncio

import pytest

from harness.goal.limits.elapsed.limit import TimeLimit
from harness.goal.limits.rounds.limit import RoundLimit
from harness.goal.limits.spend.limit import SpendLimit
from harness.goal.messages import failed_message
from harness.goal.model import (
    Approve,
    Cancel,
    CheckResult,
    NewCheck,
    Planned,
    Progress,
    Proposal,
    Question,
    Resume,
    Revise,
    Round,
    Status,
)
from harness.goal.ports import Worker
from harness.sandbox.container import ExecResult, SandboxError
from tests.goal.fakes import (
    PROPOSAL,
    Events,
    FakeApprover,
    FakePlanner,
    FakeWorker,
    run_goal,
)


def test_done_when_the_check_passes_in_a_later_round() -> None:
    worker = FakeWorker(rounds=[Round(0.01), Round(0.01)], exits=[1, 1, 0])
    outcome = run_goal(worker=worker)
    assert outcome.status is Status.DONE and outcome.progress.rounds == 2
    assert "pytest -q" in worker.messages[0] and "fix the bug" in worker.messages[0]
    assert "failed" in worker.messages[1] and "exit code 1" in worker.messages[1]


def test_nothing_runs_without_approval() -> None:
    worker = FakeWorker()
    outcome = run_goal(worker=worker, approver=FakeApprover(decisions=[Cancel()]))
    assert outcome.status is Status.CANCELLED
    assert (worker.messages, worker.commands, worker.adopted) == ([], [], None)


def test_a_comment_goes_back_to_the_planner() -> None:
    planner = FakePlanner(Planned(PROPOSAL, 0.0), Planned(PROPOSAL, 0.0))
    approver = FakeApprover(decisions=[Revise("smaller"), Approve()])
    outcome = run_goal(planner=planner, approver=approver)
    assert outcome.status is Status.DONE
    assert planner.comments == [None, "smaller"]


def test_the_user_can_replace_the_check() -> None:
    planner, worker = FakePlanner(), FakeWorker()
    approver = FakeApprover(decisions=[NewCheck("make test"), Approve()])
    run_goal(planner=planner, worker=worker, approver=approver)
    assert worker.commands[0] == "make test"
    assert planner.comments == [None]


def test_a_blank_check_cannot_be_approved() -> None:
    planner = FakePlanner(Planned(Proposal("u", ("s",), ""), 0.0))
    worker, events = FakeWorker(), Events()
    approver = FakeApprover(decisions=[Approve(), NewCheck("t"), Approve()])
    run_goal(planner=planner, worker=worker, approver=approver, reporter=events)
    assert "needs_check" in events.kinds()
    assert worker.commands == ["t", "t"]


def test_no_proposal_ends_the_goal() -> None:
    planner = FakePlanner(Planned(None, 0.0, "the agent proposed no plan"))
    worker = FakeWorker()
    outcome = run_goal(planner=planner, worker=worker)
    assert outcome.status is Status.FAILED
    assert outcome.detail == "the agent proposed no plan"
    assert (worker.messages, worker.commands, worker.adopted) == ([], [], None)


def test_a_check_that_already_passes_asks_first() -> None:
    worker = FakeWorker(exits=[0])
    outcome = run_goal(worker=worker, approver=FakeApprover(start=False))
    assert outcome.status is Status.CANCELLED
    assert (worker.messages, worker.adopted) == ([], None)  # the old plan stays


@pytest.mark.parametrize("limit", [RoundLimit(2), SpendLimit(0.02, True)])
def test_a_limit_stops_the_loop(limit) -> None:
    worker = FakeWorker(rounds=[Round(0.01)] * 3, exits=[1] * 4)
    outcome = run_goal(worker=worker, limits=[limit])
    assert outcome.status is Status.LIMIT and outcome.progress.rounds == 2


def test_planning_cost_counts_toward_the_spend_limit() -> None:
    planner = FakePlanner(Planned(PROPOSAL, 0.30))
    outcome = run_goal(planner=planner, limits=[SpendLimit(0.25, True)])
    assert outcome.status is Status.LIMIT and outcome.progress.rounds == 0


def test_a_failed_turn_stops_the_goal() -> None:
    worker = FakeWorker(rounds=[Round(0.0, error="RateLimitError")])
    outcome = run_goal(worker=worker)
    assert outcome.status is Status.FAILED and outcome.detail == "RateLimitError"
    assert worker.commands == ["pytest -q"]


def test_a_question_skips_the_check_and_only_a_yes_changes_it() -> None:
    asked = Round(0.0, question=Question("tests are in make", "make test"))
    for answer, command in [
        (Resume(accept_check=True), "make test"),
        (Resume(accept_check=False, comment="use pytest"), "pytest -q"),
    ]:
        worker = FakeWorker(rounds=[asked, Round(0.0)], exits=[1, 0])
        outcome = run_goal(worker=worker, approver=FakeApprover(answers=[answer]))
        assert outcome.status is Status.DONE
        assert worker.commands == ["pytest -q", command]


def test_saying_no_to_a_question_stops() -> None:
    worker = FakeWorker(rounds=[Round(0.0, question=Question("the goal is wrong"))])
    outcome = run_goal(worker=worker, approver=FakeApprover(answers=[Cancel()]))
    assert outcome.status is Status.STOPPED
    assert outcome.detail == "you said no to the agent"  # not the agent's words


def test_a_dead_sandbox_is_a_failed_goal() -> None:
    class Dead(FakeWorker):
        async def run(self, command: str, timeout_s: float) -> ExecResult:
            raise SandboxError("the container is gone")

    outcome = run_goal(worker=Dead())
    assert outcome.status is Status.FAILED
    assert outcome.detail == "the container is gone"


def test_waiting_for_the_user_is_not_counted() -> None:
    now = [0.0]

    class Slow(FakeApprover):
        def review(self, goal, proposal, limits):
            now[0] += 10_000
            return super().review(goal, proposal, limits)

    outcome = run_goal(approver=Slow(), limits=[TimeLimit(900)], clock=lambda: now[0])
    assert outcome.status is Status.DONE and outcome.progress.seconds == 0


def test_the_planner_is_closed_however_the_run_ends() -> None:
    class Interrupted(FakePlanner):
        async def propose(self, goal, comment=None):
            raise asyncio.CancelledError

    cancelled, done, interrupted = FakePlanner(), FakePlanner(), Interrupted()
    run_goal(planner=cancelled, approver=FakeApprover(decisions=[Cancel()]))
    run_goal(planner=done)
    with pytest.raises(asyncio.CancelledError):
        run_goal(planner=interrupted)
    assert cancelled.closed and done.closed and interrupted.closed


def test_any_check_and_limit_plug_in_without_touching_the_runner() -> None:
    class PassesOnRun:
        description = "mine"

        def __init__(self, passing: int) -> None:
            self.passing, self.runs = passing, 0

        async def run(self, worker: Worker) -> CheckResult:
            self.runs += 1
            return CheckResult(self.runs == self.passing, "")

    class SevenRounds:
        def describe(self) -> str:
            return "7 rounds"

        def reached(self, progress: Progress) -> str | None:
            return "seven" if progress.rounds == 7 else None

    def run(passing: int):
        return run_goal(
            worker=FakeWorker(rounds=[Round(0.0)] * 7),
            make_check=lambda command: PassesOnRun(passing),
            limits=[SevenRounds()],
        )

    done, stopped = run(passing=2), run(passing=0)
    assert done.status is Status.DONE and done.progress.rounds == 1
    assert stopped.status is Status.LIMIT and stopped.progress.rounds == 7


def test_the_agent_is_told_that_the_check_timed_out() -> None:
    message = failed_message("make test", CheckResult(False, "", timed_out=True))
    assert "`make test` timed out after 600 s" in message
    assert "exit code" not in message


def test_the_events_record_what_was_asked_sent_and_answered() -> None:
    asked = Round(0.0, question=Question("tests are in make", "make test"))
    worker, events = FakeWorker(rounds=[asked, Round(0.0)]), Events()
    planner = FakePlanner(Planned(PROPOSAL, 0.0), Planned(PROPOSAL, 0.0))
    approver = FakeApprover(
        decisions=[Revise("smaller"), Approve()],
        answers=[Resume(accept_check=True)],
    )
    run_goal(planner=planner, worker=worker, approver=approver, reporter=events)
    data = {kind: [d for k, d in events if k == kind] for kind in events.kinds()}
    assert data["planning"] == [
        {"goal": "fix the bug"},
        {"goal": "fix the bug", "comment": "smaller"},
    ]
    assert [d["message"] for d in data["round"]] == worker.messages
    assert data["answer"] == [
        {"answer": "continue", "new_check_accepted": True, "comment": ""}
    ]

    events = Events()
    run_goal(
        worker=FakeWorker(rounds=[asked]),
        approver=FakeApprover(answers=[Cancel()]),
        reporter=events,
    )
    assert events[-1] == (
        "answer",
        {"answer": "stop", "new_check_accepted": False, "comment": ""},
    )


def test_a_comment_that_yields_no_proposal_keeps_the_plan() -> None:
    planner = FakePlanner(Planned(PROPOSAL, 0.0), Planned(None, 0.0, "boom"))
    approver = FakeApprover(decisions=[Revise("smaller"), Approve()])
    worker, events = FakeWorker(), Events()
    outcome = run_goal(
        planner=planner, worker=worker, approver=approver, reporter=events
    )
    assert outcome.status is Status.DONE and worker.adopted == PROPOSAL
    assert ("no_new_proposal", {"reason": "boom"}) in events


def test_only_the_run_before_any_work_is_marked() -> None:
    events = Events()
    run_goal(reporter=events)
    assert [data["before"] for kind, data in events if kind == "check"] == [True, False]
