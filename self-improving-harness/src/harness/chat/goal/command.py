"""``/goal <text>``: plan, get approval, work until the check passes."""

from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from functools import partial

from harness.agent.planning import LookSession
from harness.chat.commands.registry import ChatContext, Command
from harness.chat.goal.screen import GoalScreen
from harness.chat.render import render_box
from harness.goal.approval.terminal.approver import TerminalApprover
from harness.goal.checks.registry import build_check
from harness.goal.limits.registry import build_limits
from harness.goal.model import Outcome, Progress, Status
from harness.goal.planning.planner import SandboxPlanner
from harness.goal.runner import GoalRunner
from harness.goal.worker import SessionWorker
from harness.workspace.snapshot import SessionCopy


def goal_command(
    open_look: Callable[[SessionCopy], AbstractAsyncContextManager[LookSession]],
    price_known: bool,
) -> Command:
    def run(context: ChatContext, goal: str) -> None:
        if not goal:
            context.say("say what the goal is: /goal <text>")
            return
        screen = GoalScreen(context)
        session = context.session
        runner = GoalRunner(
            planner=SandboxPlanner(lambda: open_look(session.copy), screen.watch),
            worker=SessionWorker(session, screen.watch),
            approver=TerminalApprover(
                context.prompt, context.say, partial(render_box, context.console)
            ),
            reporter=screen,
            limits=build_limits(price_known),
            make_check=build_check,
        )
        try:
            outcome = context.wait(runner.run(goal))
        except KeyboardInterrupt:
            outcome = Outcome(Status.CANCELLED, "interrupted", Progress())
        except Exception as error:  # noqa: BLE001 - the chat must go on
            detail = f"{type(error).__name__}: {error}"
            outcome = Outcome(Status.FAILED, detail, Progress())
        screen.finish(outcome)

    return Command(
        "/goal",
        "/goal   work until a check passes: /goal <text>",
        run,
        takes_argument=True,
    )
