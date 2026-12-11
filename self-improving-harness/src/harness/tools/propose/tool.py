"""The planner's proposal for a goal, kept until it is taken."""

from collections.abc import Callable, Coroutine
from dataclasses import dataclass
from typing import Any

_FINDINGS_CHARS = 2000


@dataclass(frozen=True)
class Proposed:
    understanding: str
    steps: tuple[str, ...]
    check: str
    findings: str


class ProposalState:
    def __init__(self) -> None:
        self._latest: Proposed | None = None

    def record(self, proposed: Proposed) -> None:
        self._latest = proposed

    def take(self) -> Proposed | None:
        """The latest proposal, which is then forgotten."""
        latest, self._latest = self._latest, None
        return latest


def _is_text(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def make_propose(state: ProposalState) -> Callable[..., Coroutine[Any, Any, dict]]:
    # The inner function's name and signature are what the model is shown.
    async def propose(
        understanding: str, steps: list[str], check: str, findings: str = ""
    ) -> dict:
        if not _is_text(understanding):
            return {"error": "understanding must be text that says what was asked."}
        if not isinstance(steps, list) or not steps or not all(map(_is_text, steps)):
            return {"error": "steps must be a list of non-empty strings, at least one."}
        if not isinstance(check, str) or not isinstance(findings, str):
            return {"error": "check and findings must be text."}
        state.record(
            Proposed(understanding, tuple(steps), check, findings[:_FINDINGS_CHARS])
        )
        return {"proposed": "The user will review it. End your turn now."}

    return propose
