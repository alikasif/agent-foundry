from dataclasses import replace

import pytest

from harness.goal.approval.terminal.approver import TerminalApprover
from harness.goal.model import (
    Answer,
    Approve,
    Cancel,
    Decision,
    NewCheck,
    Question,
    Resume,
    Revise,
)
from tests.goal.fakes import PROPOSAL


class Terminal:
    """Types the given lines, and keeps what was said and asked, in order."""

    def __init__(self, *typed: str | None) -> None:
        self.typed = list(typed)
        self.log: list[str] = []
        self.boxes: list[tuple[str, str]] = []
        self.approver = TerminalApprover(self.ask, self.log.append, self.show)

    def show(self, title: str, text: str) -> None:
        self.boxes.append((title, text))
        self.log.append(f"[box] {title}")

    def ask(self, prompt: str) -> str | None:
        self.log.append(prompt)
        return self.typed.pop(0)

    def said_before_asking(self) -> str:
        return "\n".join(self.log[: self.log.index("> ")])


@pytest.mark.parametrize(
    ("typed", "decision"),
    [
        (["y"], Approve()),
        (["YES "], Approve()),
        (["n"], Cancel()),
        ([None], Cancel()),
        (["check make test"], NewCheck("make test")),
        (["skip the docs"], Revise("skip the docs")),
        (["", "  ", "y"], Approve()),  # an empty line asks again, it never approves
        (["check", "y"], Approve()),  # "check" with no command asks again
    ],
)
def test_what_the_user_types_at_the_plan(
    typed: list[str | None], decision: Decision
) -> None:
    terminal = Terminal(*typed)

    assert terminal.approver.review("goal", PROPOSAL, []) == decision
    assert terminal.typed == []


def test_the_limits_are_shown_before_the_question() -> None:
    terminal = Terminal("y")

    terminal.approver.review("goal", PROPOSAL, ["5 rounds", "15 minutes"])

    said = terminal.said_before_asking()
    assert "exit code 0 means done" in said
    assert "pytest -q" not in said  # the proposal's box has it
    assert "limits: 5 rounds, 15 minutes" in said
    assert (
        'approve? y = start, n = cancel, "check <command>" = other check, '
        "or say what to change" in said
    )

    blank = Terminal("n")
    blank.approver.review("goal", replace(PROPOSAL, check=" "), [])

    assert "no check" in blank.said_before_asking()


@pytest.mark.parametrize(
    ("typed", "yes"), [("y", True), ("", False), ("n", False), (None, False)]
)
def test_start_anyway_defaults_to_no(typed: str | None, yes: bool) -> None:
    assert Terminal(typed).approver.start_anyway() is yes


@pytest.mark.parametrize(
    ("typed", "answer"),
    [
        (["y"], Resume(accept_check=True)),
        (["n"], Cancel()),
        ([None], Cancel()),
        (["keep it, use -x"], Resume(accept_check=False, comment="keep it, use -x")),
        (["", "n"], Cancel()),
    ],
)
def test_answers_to_a_question(typed: list[str | None], answer: Answer) -> None:
    terminal = Terminal(*typed)

    question = Question("the check needs a network", "pytest -q tests/unit")

    assert terminal.approver.answer(question) == answer
    assert [text for _, text in terminal.boxes] == [
        "the check needs a network",
        "pytest -q tests/unit",
    ]
    said = terminal.said_before_asking()
    assert "needs a network" not in said and "tests/unit" not in said


def test_a_new_check_is_shown_in_a_box() -> None:
    terminal = Terminal("check make test")

    terminal.approver.review("goal", PROPOSAL, [])

    assert terminal.boxes == [("new check", "make test")]
