"""What the chat counts of the model's use: per turn, and for the whole chat."""

from dataclasses import asdict, dataclass

from rich.console import Console

from harness.agent.session import Step
from harness.chat.render import render_estimate, render_totals, render_turn
from harness.metering.estimate import (
    CONTEXT_NOW,
    Estimate,
    History,
    estimate,
    open_steps,
)
from harness.metering.pricing import Price, cost
from harness.metering.usage import Usage
from harness.trace.writer import TraceWriter

_LIMIT_ERROR = "LlmCallsLimitExceededError"


@dataclass(frozen=True)
class TurnReport:
    cost: float | None
    status: str  # "done", "limit", "failed" or "interrupted"


class Meter:
    """Counts the steps of a turn, says and traces what it used, and totals them.

    A turn is ``start``, any number of ``note`` and ``estimate`` calls, then
    ``report``.
    """

    def __init__(
        self,
        console: Console,
        trace: TraceWriter,
        price: Price | None,
        history: History | None,
    ) -> None:
        self._console = console
        self._trace = trace
        self._price = price
        self._history = history
        self._total = Usage()  # all turns of the chat, resets included
        self._turns = 0
        self._used = Usage()  # the turn under way
        self._searches = 0  # queries that worked, this turn
        self._searched = 0  # ... and in all turns of the chat
        self._planned = 0
        self._open: int | None = None  # open steps at the turn's first valid plan
        self._status = "done"  # unless a step says the turn went wrong
        self._latest = 0  # prompt tokens of the latest model call
        self._guess: Estimate | None = None  # the first of the turn

    def start(self) -> None:
        """A new turn."""
        self._used, self._planned, self._guess = Usage(), 0, None
        self._searches = 0
        self._open, self._status = None, "done"

    def new_chat(self) -> None:
        """A new session starts with no chat behind it."""
        self._latest = 0

    def note(self, step: Step) -> None:
        """Count what a step says of the model's use, as it comes."""
        if step.kind == "usage":
            data = step.data
            self._used.add(data["prompt"], data["output"], data["cached"])
            self._latest = data["prompt"]
        elif step.kind == "tool_call" and step.name == "plan":
            steps = step.data.get("steps")
            self._planned = len(steps) if isinstance(steps, list) else 0
        elif step.kind == "tool_result" and step.name == "web_search":
            worked = step.data.get("searches")
            self._searches += len(worked) if isinstance(worked, list) else 0
        elif step.kind == "error":
            message = str(step.data.get("message", ""))
            limit = message.startswith(_LIMIT_ERROR)
            self._status = "limit" if limit else "failed"

    def estimate(self, step: Step) -> None:
        """Under a plan that is shown, say and trace what its open steps will use."""
        if step.kind != "tool_call" or step.name != "plan":
            return
        if (open_ := open_steps(step.data)) is None:
            return
        context = self._latest or CONTEXT_NOW
        guess = estimate(open_, context, self._history, self._price)
        render_estimate(self._console, guess)
        data = {**asdict(guess), "steps": open_}
        self._trace.write("estimate", data=data)
        self._guess = self._guess or guess
        if self._open is None:
            self._open = open_

    def report(self, seconds: float, ended: str = "done") -> TurnReport:
        """Say and trace what the turn used, whatever way it ended.

        ``ended`` is "done", "interrupted" or "failed"; a turn that was done but
        had an error step is "failed", or "limit" for the call limit.
        """
        used, spent = self._used, cost(self._price, self._used)
        status = self._status if ended == "done" else ended
        render_turn(self._console, used, spent, seconds, self._guess, self._searches)
        self._trace.write(
            "turn",
            data={
                "calls": used.calls,
                "prompt": used.prompt,
                "output": used.output,
                "cached": used.cached,
                "cost": None if spent is None else round(spent, 6),
                "seconds": round(seconds, 1),
                "searches": self._searches,
                "planned_steps": self._planned,
                "open_steps": self._open or 0,
                "status": status,
            },
        )
        self._total.merge(used)
        self._searched += self._searches
        self._turns += 1
        return TurnReport(spent, status)

    def show_totals(self) -> None:
        """The ``/usage`` lines."""
        render_totals(
            self._console,
            self._total,
            cost(self._price, self._total),
            self._turns,
            self._searched,
        )
