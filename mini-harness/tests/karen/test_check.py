from pathlib import Path

from mini_harness.karen.changes import Change, take_snapshot
from mini_harness.karen.check import check_work
from mini_harness.karen.inspect import Inspection
from mini_harness.karen.report import Item, Report
from mini_harness.router.choose import Exchange
from tests.fakes import FakeVerdicts, ScriptedInspector

REPORT = Report(items=[Item(requirement="r", status="proven", evidence="e")])
INSPECTION = Inspection(REPORT, 100, 10)


def check(
    root: Path,
    before,
    inspector: ScriptedInspector,
    verdicts: FakeVerdicts,
    answer: str | None = "Done.",
    earlier: Exchange | None = None,
) -> None:
    check_work(root, before, "make it", earlier, lambda: answer, inspector, verdicts)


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
