from collections.abc import Callable
from pathlib import Path
from typing import Protocol

from mini_harness.karen.changes import Change, Snapshot, find_changes, take_snapshot
from mini_harness.karen.inspect import Inspection, Inspector, Job
from mini_harness.router.choose import Exchange


class Verdicts(Protocol):
    """Told how the check goes, to show it."""

    def checking(self, changes: list[Change]) -> None: ...

    def judged(self, inspection: Inspection) -> None: ...

    def not_checked(self, reason: str) -> None: ...


def check_work(
    root: Path,
    before: Snapshot,
    request: str,
    earlier: Exchange | None,
    answer: Callable[[], str | None],  # the loop's last answer, None if it has none
    inspector: Inspector,
    verdicts: Verdicts,
) -> None:
    """After a turn: if files changed and the loop answered, she inspects the work.

    `before` is the snapshot taken before the user's message, and `earlier` the
    exchange before it. Nothing happens when no file changed.
    """
    changes = find_changes(before, take_snapshot(root))
    if not changes:
        return
    final_answer = answer()
    if not final_answer:  # None when the loop was cut short, or a blank reply
        verdicts.not_checked("the turn ended without an answer")
        return
    verdicts.checking(changes)
    verdicts.judged(inspector.inspect(Job(request, earlier, final_answer, changes)))
