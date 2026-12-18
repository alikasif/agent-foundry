from collections.abc import Callable
from pathlib import Path

from mini_harness.karen.changes import Change, take_snapshot
from mini_harness.karen.check import check_work
from mini_harness.karen.inspect import Inspection
from mini_harness.karen.report import Item, Report, findings
from mini_harness.router.choose import Exchange
from tests.fakes import FakeVerdicts, ScriptedInspector

REPORT = Report(items=[Item(requirement="r", status="proven", evidence="e")])
INSPECTION = Inspection(REPORT, 100, 10)


def refuse_to_send(message: str) -> None:
    raise AssertionError(f"nothing should have been sent back: {message}")


def check(
    root: Path,
    before,
    inspector: ScriptedInspector,
    verdicts: FakeVerdicts,
    answer: str | None = "Done.",
    earlier: Exchange | None = None,
    send: Callable[[str], None] | None = None,
) -> None:
    check_work(
        root,
        before,
        "make it",
        earlier,
        lambda: answer,
        send or refuse_to_send,
        inspector,
        verdicts,
    )


def test_when_no_file_changed_she_is_never_called_and_nothing_is_shown(
    tmp_path: Path,
):
    (tmp_path / "a.txt").write_text("a")
    inspector, verdicts = ScriptedInspector([]), FakeVerdicts()

    check(tmp_path, take_snapshot(tmp_path), inspector, verdicts)

    assert inspector.jobs == []
    assert verdicts.events == []


def test_no_answer_and_no_change_is_silent(tmp_path: Path):
    inspector, verdicts = ScriptedInspector([]), FakeVerdicts()

    check(tmp_path, take_snapshot(tmp_path), inspector, verdicts, answer=None)

    assert verdicts.events == []


def test_a_change_makes_her_inspect_with_the_request_the_answer_and_the_diff(
    tmp_path: Path,
):
    (tmp_path / "a.txt").write_text("old\n")
    before = take_snapshot(tmp_path)
    (tmp_path / "a.txt").write_text("new\n")
    (tmp_path / "b.txt").write_text("b\n")
    earlier = Exchange("q", "a")
    inspector, verdicts = ScriptedInspector([INSPECTION]), FakeVerdicts()

    check(tmp_path, before, inspector, verdicts, earlier=earlier)

    [job] = inspector.jobs
    assert (job.request, job.earlier, job.answer) == ("make it", earlier, "Done.")
    assert [(c.path, c.kind) for c in job.changes] == [
        ("a.txt", "changed"),
        ("b.txt", "added"),
    ]


def test_the_changes_are_those_since_before_the_message_not_earlier_ones(
    tmp_path: Path,
):
    (tmp_path / "earlier.txt").write_text("from an earlier turn")
    before = take_snapshot(tmp_path)
    (tmp_path / "now.txt").write_text("from this turn")
    inspector, verdicts = ScriptedInspector([INSPECTION]), FakeVerdicts()

    check(tmp_path, before, inspector, verdicts)

    assert [c.path for c in inspector.jobs[0].changes] == ["now.txt"]


def test_what_she_finds_is_shown_after_it_is_said_that_she_is_checking(
    tmp_path: Path,
):
    before = take_snapshot(tmp_path)
    (tmp_path / "a.txt").write_text("a")
    inspector, verdicts = ScriptedInspector([INSPECTION]), FakeVerdicts()

    check(tmp_path, before, inspector, verdicts)

    assert verdicts.events == [
        (
            "checking",
            [Change("a.txt", "added", "--- before\n+++ after\n@@ -0,0 +1 @@\n+a")],
        ),
        ("judged", INSPECTION),
    ]


def test_an_inspection_with_no_report_is_shown_too(tmp_path: Path):
    before = take_snapshot(tmp_path)
    (tmp_path / "a.txt").write_text("a")
    no_report = Inspection(None, 5, 1)
    inspector, verdicts = ScriptedInspector([no_report]), FakeVerdicts()

    check(tmp_path, before, inspector, verdicts)

    assert verdicts.events[-1] == ("judged", no_report)


def test_a_change_without_an_answer_is_reported_as_not_checked(tmp_path: Path):
    before = take_snapshot(tmp_path)
    (tmp_path / "a.txt").write_text("a")
    inspector, verdicts = ScriptedInspector([]), FakeVerdicts()

    check(tmp_path, before, inspector, verdicts, answer=None)

    assert inspector.jobs == []
    assert verdicts.events == [
        ("not_checked", "the turn ended without an answer"),
    ]


def test_the_answer_is_asked_for_only_when_files_changed(tmp_path: Path):
    asked: list[str] = []

    def answer() -> str | None:
        asked.append("asked")
        return "ok"

    check_work(
        tmp_path,
        take_snapshot(tmp_path),
        "go",
        None,
        answer,
        refuse_to_send,
        ScriptedInspector([]),
        FakeVerdicts(),
    )

    assert asked == []


def test_a_blank_answer_is_no_answer_so_she_is_not_called(tmp_path: Path):
    before = take_snapshot(tmp_path)
    (tmp_path / "a.txt").write_text("a")
    inspector, verdicts = ScriptedInspector([]), FakeVerdicts()

    check(tmp_path, before, inspector, verdicts, answer="")

    assert inspector.jobs == []
    assert verdicts.events == [("not_checked", "the turn ended without an answer")]


# --- the second attempt ---

NO = Inspection(
    Report(items=[Item(requirement="r", status="contradicted", evidence="e")]), 10, 2
)


class Loop:
    """The working loop, as check_work sees it: it answers, and does more work when
    sent a message. `work` is what it does to the files when sent back."""

    def __init__(self, root: Path, work, answers: list[str | None]) -> None:
        self.root = root
        self.work = work
        self.answers = list(answers)
        self.sent: list[str] = []

    def answer(self) -> str | None:
        return self.answers[0]

    def send(self, message: str) -> None:
        self.sent.append(message)
        self.work(self.root)
        self.answers.pop(0)


def writes_fix(root: Path) -> None:
    (root / "b.txt").write_text("fix")


def check_with_loop(
    loop: Loop, before, inspector: ScriptedInspector, verdicts: FakeVerdicts
) -> None:
    check_work(
        loop.root,
        before,
        "make it",
        Exchange("q", "a"),
        loop.answer,
        loop.send,
        inspector,
        verdicts,
    )


def first_attempt(tmp_path: Path):
    """The snapshot before the message, after which the first attempt wrote a.txt."""
    before = take_snapshot(tmp_path)
    (tmp_path / "a.txt").write_text("first try")
    return before


def test_a_no_sends_her_findings_to_the_loop_and_she_checks_again(tmp_path: Path):
    before = first_attempt(tmp_path)
    loop = Loop(tmp_path, writes_fix, ["One.", "Two."])
    inspector, verdicts = ScriptedInspector([NO, INSPECTION]), FakeVerdicts()

    check_with_loop(loop, before, inspector, verdicts)

    assert NO.report is not None
    assert loop.sent == [findings(NO.report)]
    assert [event[0] for event in verdicts.events] == [
        "checking",
        "judged",
        "sent_back",
        "checking",
        "judged",
    ]


def test_the_second_judgement_uses_the_original_request_exchange_and_snapshot(
    tmp_path: Path,
):
    (tmp_path / "old.txt").write_text("old")
    before = take_snapshot(tmp_path)
    (tmp_path / "a.txt").write_text("first try")
    loop = Loop(tmp_path, writes_fix, ["One.", "Two."])
    inspector = ScriptedInspector([NO, INSPECTION])

    check_with_loop(loop, before, inspector, FakeVerdicts())

    first, second = inspector.jobs
    assert (first.request, first.earlier) == ("make it", Exchange("q", "a"))
    assert (second.request, second.earlier) == (first.request, first.earlier)
    assert [c.path for c in first.changes] == ["a.txt"]
    assert [c.path for c in second.changes] == ["a.txt", "b.txt"]  # the whole change
    assert (first.answer, second.answer) == ("One.", "Two.")


def test_a_go_is_not_sent_back(tmp_path: Path):
    before = first_attempt(tmp_path)
    inspector, verdicts = ScriptedInspector([INSPECTION]), FakeVerdicts()

    check(tmp_path, before, inspector, verdicts)

    assert len(inspector.jobs) == 1
    assert ("sent_back",) not in verdicts.events


def test_an_inspection_with_no_report_is_not_sent_back(tmp_path: Path):
    before = first_attempt(tmp_path)
    inspector, verdicts = ScriptedInspector([Inspection(None, 1, 1)]), FakeVerdicts()

    check(tmp_path, before, inspector, verdicts)

    assert len(inspector.jobs) == 1
    assert ("sent_back",) not in verdicts.events


def test_a_report_with_no_points_is_shown_but_not_sent_back(tmp_path: Path):
    before = first_attempt(tmp_path)
    empty = Inspection(Report(items=[]), 5, 1)
    inspector, verdicts = ScriptedInspector([empty]), FakeVerdicts()

    check(tmp_path, before, inspector, verdicts)

    assert len(inspector.jobs) == 1
    assert verdicts.events[-1] == ("judged", empty)
    assert ("sent_back",) not in verdicts.events


def test_a_second_no_stops_and_is_shown(tmp_path: Path):
    before = first_attempt(tmp_path)
    loop = Loop(tmp_path, writes_fix, ["One.", "Two."])
    inspector, verdicts = ScriptedInspector([NO, NO]), FakeVerdicts()

    check_with_loop(loop, before, inspector, verdicts)

    assert len(inspector.jobs) == 2
    assert len(loop.sent) == 1
    assert verdicts.events[-1] == ("judged", NO)


def test_a_second_attempt_that_ends_without_an_answer_is_not_checked(tmp_path: Path):
    before = first_attempt(tmp_path)
    loop = Loop(tmp_path, writes_fix, ["One.", None])
    inspector, verdicts = ScriptedInspector([NO]), FakeVerdicts()

    check_with_loop(loop, before, inspector, verdicts)

    assert len(inspector.jobs) == 1
    assert verdicts.events[-2:] == [
        ("sent_back",),
        ("not_checked", "the turn ended without an answer"),
    ]


def test_a_second_attempt_that_undoes_every_change_is_not_checked_and_says_so(
    tmp_path: Path,
):
    before = first_attempt(tmp_path)
    loop = Loop(tmp_path, lambda root: (root / "a.txt").unlink(), ["One.", "Two."])
    inspector, verdicts = ScriptedInspector([NO]), FakeVerdicts()

    check_with_loop(loop, before, inspector, verdicts)

    assert len(inspector.jobs) == 1
    assert verdicts.events[-2:] == [
        ("sent_back",),
        (
            "not_checked",
            "the second attempt left every file as it was before your message",
        ),
    ]
