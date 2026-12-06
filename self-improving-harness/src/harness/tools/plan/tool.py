"""The plan for the current message, and the gate that code waits behind."""

from collections.abc import Callable, Coroutine
from pathlib import Path
from typing import Any

_GATED = ("bash", "python")
_REFUSAL = "Call plan first: say what you understood and list the steps."


class PlanState:
    """The plan of the chat, and whether one was made for the current message.

    The plan is kept across messages; ``reset`` clears only the flag that the gate
    reads. With a ``path``, every plan is also written there as a checklist.
    """

    def __init__(self, path: Path | None = None) -> None:
        self._path = path
        self.planned = False
        self.understanding = ""
        self.steps: list[str] = []
        self.done = 0
        self.carried = ""  # the open plan as the message began; it never changes

    def reset(self) -> None:
        """A new message: code waits for a ``plan`` call again.

        The plan with open steps is also captured, for the prompt of this whole
        message: a ``plan`` call must not change the start of the request.
        """
        self.planned = False
        self.carried = self.text() if self.unfinished else ""

    def clear(self) -> None:
        """Forget the plan too, as a new chat does."""
        self.planned = False
        self.carried = ""
        self.understanding = ""
        self.steps = []
        self.done = 0

    def record(self, understanding: str, steps: list[str], done: int) -> None:
        self.planned = True
        self.understanding = understanding
        self.steps = list(steps)
        self.done = done

    @property
    def unfinished(self) -> bool:
        return self.done < len(self.steps)

    def checklist(self) -> str:
        """The numbered steps, finished ones marked."""
        return "\n".join(
            f"{number}. [{'x' if number <= self.done else ' '}] {step}"
            for number, step in enumerate(self.steps, 1)
        )

    def text(self) -> str:
        """The understanding above the checklist; empty when there is no plan."""
        if not self.steps:
            return ""
        return f"{self.understanding}\n\n{self.checklist()}"

    def save(self) -> str | None:
        """Write the file, if there is a path. The error as one line, or None."""
        if self._path is None:
            return None
        boxes = "\n".join(
            f"- [{'x' if number <= self.done else ' '}] {step}"
            for number, step in enumerate(self.steps, 1)
        )
        try:
            self._path.write_text(
                f"# Plan\n\n{self.understanding}\n\n{boxes}\n", encoding="utf-8"
            )
        except OSError as error:
            return f"plan.md was not saved: {' '.join(str(error).split())}"
        return None


def check_gate(state: PlanState, tool_name: str) -> dict | None:
    """The refusal to answer ``tool_name`` with, or None to let it run."""
    if tool_name in _GATED and not state.planned:
        return {"error": _REFUSAL}
    return None


def _is_text(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _problem(understanding: object, steps: object, done: object) -> str | None:
    """Why the arguments are no plan. ADK passes on whatever the model sent."""
    if not _is_text(understanding):
        return "understanding must be text that says what was asked."
    if not isinstance(steps, list) or not steps or not all(map(_is_text, steps)):
        return "steps must be a list of at least one step, each a non-empty string."
    # A bool is an int to Python, but not a count of steps.
    whole = isinstance(done, int) and not isinstance(done, bool)
    if not whole or not 0 <= done <= len(steps):
        return f"done must be a whole number from 0 to {len(steps)}."
    return None


def make_plan(state: PlanState) -> Callable[..., Coroutine[Any, Any, dict]]:
    # The inner function's name and signature are what the model is shown.
    async def plan(understanding: str, steps: list[str], done: int = 0) -> dict:
        problem = _problem(understanding, steps, done)
        if problem is not None:
            return {"error": problem}
        state.record(understanding, steps, done)
        reply = {"plan": state.checklist()}
        if (warning := state.save()) is not None:
            reply["warning"] = warning
        return reply

    return plan
