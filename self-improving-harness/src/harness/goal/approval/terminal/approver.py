"""Asks the user in the terminal."""

from collections.abc import Callable, Sequence

from harness.goal.model import (
    Answer,
    Approve,
    Cancel,
    Decision,
    NewCheck,
    Proposal,
    Question,
    Resume,
    Revise,
)

_YES = ("y", "yes")
_NO = ("n", "no")


class TerminalApprover:
    def __init__(
        self,
        ask: Callable[[str], str | None],
        say: Callable[[str], None],
        show: Callable[[str, str], None],
    ) -> None:
        self._ask = ask  # None: Ctrl+C or end of input
        self._say = say  # one line of our own
        self._show = show  # a titled box, for text the model or the user wrote

    def review(self, goal: str, proposal: Proposal, limits: Sequence[str]) -> Decision:
        if proposal.check.strip():
            # Its own box: text in the plan cannot pass for the check.
            self._show("check", proposal.check)
            self._say("the harness runs the check; exit code 0 means done")
        else:
            self._say("no check yet: set one to start")
        self._say(f"limits: {', '.join(limits)}")
        self._say(
            'approve? y = start, n = cancel, "check <command>" = other check, '
            "or say what to change"
        )
        while True:
            typed = self._read()
            if typed is None or typed.lower() in _NO:
                return Cancel()
            if typed.lower() in _YES:
                return Approve()
            word, _, command = typed.partition(" ")
            if word.lower() != "check":
                return Revise(typed)
            if command:
                return NewCheck(command.strip())

    def start_anyway(self) -> bool:
        self._say(
            "the check already passes, so it may not test your goal. "
            "start anyway? [y/N]"
        )
        return (self._ask("> ") or "").strip().lower() in _YES

    def answer(self, question: Question) -> Answer:
        self._show("the agent asks", question.reason)
        if question.new_check:
            self._show("new check, used if you say y", question.new_check)
        self._say("go on? y = yes, n = stop, or say what to do (keeps the old check)")
        typed = self._read()
        if typed is None or typed.lower() in _NO:
            return Cancel()
        if typed.lower() in _YES:
            return Resume(accept_check=True)
        return Resume(accept_check=False, comment=typed)

    def _read(self) -> str | None:
        """The next line that is not empty."""
        while True:
            typed = self._ask("> ")
            if typed is None:
                return None
            if typed.strip():
                return typed.strip()
