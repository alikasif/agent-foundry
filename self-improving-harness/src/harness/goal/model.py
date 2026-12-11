"""The plain data of a goal."""

from dataclasses import dataclass
from enum import StrEnum

CHECK_TIMEOUT_S = 600


@dataclass(frozen=True)
class Proposal:
    understanding: str
    steps: tuple[str, ...]
    check: str  # a shell command
    findings: str = ""  # what the planner learned, for the worker


@dataclass(frozen=True)
class Planned:
    proposal: Proposal | None
    cost: float | None
    reason: str = ""  # why there is no proposal


@dataclass(frozen=True)
class Question:
    """The agent says the goal or the check is wrong."""

    reason: str
    new_check: str | None = None


@dataclass(frozen=True)
class Turn:
    cost: float | None
    error: str | None = None


@dataclass(frozen=True)
class Round:
    cost: float | None
    error: str | None = None
    question: Question | None = None


@dataclass(frozen=True)
class CheckResult:
    passed: bool
    output: str
    exit_code: int | None = None
    timed_out: bool = False


@dataclass
class Progress:
    """What a goal has used so far."""

    rounds: int = 0
    spent: float | None = 0.0  # None: some cost was unknown
    seconds: float = 0.0

    def charge(self, cost: float | None) -> None:
        if self.spent is None or cost is None:
            self.spent = None
        else:
            self.spent += cost


class Status(StrEnum):
    DONE = "done"
    LIMIT = "limit"
    CANCELLED = "cancelled"
    STOPPED = "stopped"
    FAILED = "failed"


@dataclass(frozen=True)
class Outcome:
    status: Status
    detail: str
    progress: Progress


# What the user may answer to a plan, and to a question.


@dataclass(frozen=True)
class Approve:
    pass


@dataclass(frozen=True)
class Cancel:
    pass


@dataclass(frozen=True)
class Revise:
    comment: str


@dataclass(frozen=True)
class NewCheck:
    command: str


@dataclass(frozen=True)
class Resume:
    accept_check: bool
    comment: str = ""


Decision = Approve | Cancel | Revise | NewCheck
Answer = Resume | Cancel
