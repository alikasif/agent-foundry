"""How a goal looks in the chat."""

import time
from collections.abc import AsyncGenerator

from harness.agent.session import Step
from harness.chat.commands.registry import ChatContext
from harness.chat.render import render_step
from harness.chat.turn import say_changed, show_steps
from harness.goal.checks.tampering import changed_tests
from harness.goal.model import CHECK_TIMEOUT_S, Outcome, Progress, Status, Turn
from harness.metering.usage import format_cost, format_duration


def _check_line(check: dict) -> str:
    if check["passed"]:
        before = check["before"]
        return "the check already passes, before any work" if before else "check passed"
    code = check["exit_code"]
    why = "no exit code" if code is None else f"exit {code}"
    if check["timed_out"]:
        why = f"timed out after {CHECK_TIMEOUT_S} s"
    if check["before"]:
        return f"the check fails now, before any work ({why}) - as expected"
    return f"check failed ({why}): {check['command']}"


class GoalScreen:
    """Shows a goal: the turns of its agents, its events, and how it ended."""

    def __init__(self, context: ChatContext) -> None:
        self._context = context

    async def watch(self, steps: AsyncGenerator[Step]) -> Turn:
        meter = self._context.meter
        meter.start()
        started = time.monotonic()
        try:
            error = await show_steps(self._context, steps)
        except BaseException:  # Ctrl+C: what the turn used still counts
            meter.report(time.monotonic() - started, "interrupted")
            raise
        report = meter.report(time.monotonic() - started)
        return Turn(report.cost, error if report.status == "failed" else None)

    def event(self, kind: str, data: dict) -> None:
        context = self._context
        context.trace.write("goal", kind, data)
        match kind:
            case "planning":
                context.say("looking at the project (read-only)...")
            case "proposal":
                shown = {key: data[key] for key in ("understanding", "steps")}
                plan = Step("tool_call", "plan", shown)
                render_step(context.console, plan)
                context.meter.estimate(plan)
            case "no_new_proposal":
                reason = " ".join(data["reason"].split())
                context.say(f"nothing new was proposed: {reason} - the plan stays")
            case "needs_check":
                context.say('a goal needs a check: type "check <command>"')
            case "round":
                context.say(f"round {data['number']}")
            case "check":
                context.say(_check_line(data))

    def finish(self, outcome: Outcome) -> None:
        context, progress = self._context, outcome.progress
        parts = []
        if outcome.status != Status.DONE:
            parts.append(" ".join(outcome.detail.split()))
        # An interrupted goal hands no numbers back: do not make them up.
        if progress != Progress():
            rounds = f"{progress.rounds} round{'' if progress.rounds == 1 else 's'}"
            cost = format_cost(progress.spent)
            parts.append(f"{rounds}, {cost}, {format_duration(progress.seconds)}")
        context.say(f"goal {outcome.status}: {' - '.join(parts)}")
        if changes := context.changes():
            if tests := changed_tests(change.path for change in changes):
                names = ", ".join(tests)
                context.say(
                    f"test files changed: {names} - read the diff before /apply"
                )
            say_changed(context, changes)
        context.trace.write(
            "goal",
            "outcome",
            {
                "status": outcome.status,
                "detail": outcome.detail,
                "rounds": progress.rounds,
                "cost": progress.spent,
                "seconds": round(progress.seconds, 1),
            },
        )
