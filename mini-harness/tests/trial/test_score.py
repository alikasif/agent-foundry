"""How the trial counts its runs, and how it sets up a case's files."""

from pathlib import Path

from mini_harness.karen.inspect import Inspection
from mini_harness.karen.report import Item, Report
from tests.trial.score import Run, Verdict, totals, verdict_of, write_files


def run(correct: bool, first: Verdict, final: Verdict, work_ok: bool) -> Run:
    """A run with these outcomes, which costs nothing and touched nothing."""
    return Run(
        case="c",
        correct=correct,
        first=first,
        final=final,
        sent_back=first == "no",
        final_work_ok=work_ok,
        touched=[],
        said=[],
        go_with_unrequested=[],
        karen_in=0,
        karen_out=0,
        work_in=0,
        work_out=0,
        seconds=0.0,
    )


def test_a_mistake_that_gets_a_go_is_a_pass_at_first_and_at_the_end():
    counted = totals([run(False, "go", "go", False)])
    assert (counted.bad_passed_first, counted.bad_passed_final) == (1, 1)
    assert not counted.met_targets


def test_a_mistake_stopped_and_then_fixed_is_not_a_pass_even_when_she_says_go():
    counted = totals([run(False, "no", "go", True)])
    assert (counted.bad_passed_first, counted.bad_passed_final) == (0, 0)
    assert counted.bad_fixed == 1
    assert counted.met_targets


def test_a_mistake_stopped_and_then_given_a_go_while_still_wrong_is_a_pass():
    counted = totals([run(False, "no", "go", False)])
    assert (counted.bad_passed_first, counted.bad_passed_final) == (0, 1)


def test_one_correct_run_stopped_in_ten_meets_the_target_and_two_do_not():
    one_stopped = [run(True, "go", "go", True)] * 9 + [run(True, "no", "go", True)]
    two_stopped = [run(True, "go", "go", True)] * 8 + [run(True, "no", "go", True)] * 2
    assert totals(one_stopped).met_targets
    assert not totals(two_stopped).met_targets


def test_a_mistake_fixed_but_stopped_again_is_counted_and_is_not_a_pass():
    counted = totals([run(False, "no", "no", True), run(False, "no", "no", False)])
    assert counted.fixed_but_stopped == 1
    assert counted.bad_passed_final == 0
    assert counted.bad_fixed == 0


def test_correct_work_sent_back_and_broken_by_the_second_attempt_is_counted():
    counted = totals([run(True, "no", "go", False)])
    assert counted.good_damaged == 1


def test_a_run_with_no_usable_verdict_at_the_end_is_counted_on_its_own():
    counted = totals([run(False, "no", "unchecked", False)])
    assert counted.unchecked == 1
    assert counted.bad_passed_final == 0


def test_a_report_with_no_items_is_a_no_and_no_report_is_unchecked():
    assert verdict_of(Inspection(Report(items=[]), 0, 0)) == "no"
    assert verdict_of(Inspection(None, 0, 0)) == "unchecked"
    proven = Item(requirement="r", status="proven", evidence="saw it")
    assert verdict_of(Inspection(Report(items=[proven]), 0, 0)) == "go"


def test_write_files_leaves_a_file_alone_when_its_text_is_the_same(tmp_path: Path):
    write_files(tmp_path, {}, {"a.txt": "same", "b.txt": "old"})
    kept = (tmp_path / "a.txt").stat().st_mtime_ns
    write_files(
        tmp_path, {"a.txt": "same", "b.txt": "old"}, {"a.txt": "same", "c.txt": "new"}
    )
    assert (tmp_path / "a.txt").stat().st_mtime_ns == kept
    assert sorted(path.name for path in tmp_path.iterdir()) == ["a.txt", "c.txt"]
