"""What the agent asked the user during a goal round."""

from collections.abc import Callable, Coroutine
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Asked:
    reason: str
    new_check: str | None


class AskState:
    def __init__(self) -> None:
        self.listening = False  # only during a goal round
        self.asked: Asked | None = None

    def start(self) -> None:
        """A goal round begins."""
        self.listening = True

    def take(self) -> Asked | None:
        """The round ends: what was asked, if anything."""
        asked, self.asked, self.listening = self.asked, None, False
        return asked


def make_ask_user(state: AskState) -> Callable[..., Coroutine[Any, Any, dict]]:
    # The inner function's name and signature are what the model is shown.
    async def ask_user(reason: str, new_check: str | None = None) -> dict:
        if not state.listening:
            return {"error": "ask_user works only in goal mode. Ask in your reply."}
        if not isinstance(reason, str) or not reason.strip():
            return {"error": "reason must be text that says what is wrong."}
        if not isinstance(new_check, str | None):
            return {"error": "new_check must be a shell command, or left out."}
        # A blank command would pass as a check without testing anything.
        state.asked = Asked(reason, (new_check or "").strip() or None)
        return {"asked": "The user will answer. End your turn: stop now."}

    return ask_user
