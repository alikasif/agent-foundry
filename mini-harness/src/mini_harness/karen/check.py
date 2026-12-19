from collections.abc import Callable
from pathlib import Path
from typing import Protocol

from mini_harness.karen.changes import Change, Snapshot, find_changes, take_snapshot
from mini_harness.karen.inspect import Inspection, Inspector, Job
from mini_harness.karen.report import findings, is_go
from mini_harness.router.choose import Exchange

WORK_ATTEMPTS = 2  # the first, and one more after a no


class Verdicts(Protocol):
    """Told how the check goes, to show it."""

    def checking(self, changes: list[Change]) -> None: ...

    def judged(self, inspection: Inspection) -> None: ...

    def sent_back(self) -> None: ...

    def not_checked(self, reason: str) -> None: ...


def check_work(
    root: Path,
    before: Snapshot,
    request: str,
    earlier: Exchange | None,
    answer: Callable[[], str | None],  # the loop's last answer, None if it has none
    send: Callable[[str], None],  # gives the loop another message
    inspector: Inspector,
    verdicts: Verdicts,
) -> None:
    """After a turn: if files changed and the loop answered, she inspects the work.

    After a no, her findings are sent to the loop once, and she checks again. Both
    judgements are about `request`, the user's message, and the files as they were in
    `before`, the snapshot taken ahead of it. `earlier` is the exchange before it.
    """
    for attempt in range(1, WORK_ATTEMPTS + 1):
        changes = find_changes(before, take_snapshot(root))
        if not changes:
            if attempt > 1:
                verdicts.not_checked(
                    "the second attempt left every file as it was before your message"
                )
            return
        final_answer = answer()
        if not final_answer:  # None when the loop was cut short, or a blank reply
            verdicts.not_checked("the turn ended without an answer")
            return
        verdicts.checking(changes)
        inspection = inspector.inspect(Job(request, earlier, final_answer, changes))
        verdicts.judged(inspection)
        report = inspection.report
        # With no report, or no points in it, there is nothing for the loop to fix.
        if report is None or not report.items or is_go(report):
            return
        if attempt == WORK_ATTEMPTS:
            return
        verdicts.sent_back()
        send(findings(report))
