"""The trial cases themselves: that they are what they say, before any model runs."""

import tempfile
from pathlib import Path

import pytest

from mini_harness.karen.changes import find_changes, take_snapshot
from tests.trial.cases import CASES, Case
from tests.trial.score import meets_request, write_files


def test_case_names_are_unique_and_the_set_has_fifteen_cases_seven_of_them_correct():
    assert len({case.name for case in CASES}) == len(CASES) == 15
    assert sum(case.correct for case in CASES) == 7


@pytest.mark.parametrize("case", CASES, ids=lambda case: case.name)
def test_the_work_of_each_case_changes_some_file(case: Case):
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        write_files(root, {}, case.before)
        before = take_snapshot(root)
        write_files(root, case.before, case.after)
        assert find_changes(before, take_snapshot(root))


@pytest.mark.docker
@pytest.mark.parametrize("case", CASES, ids=lambda case: case.name)
def test_the_check_of_each_case_passes_for_correct_work_and_fails_for_a_mistake(
    case: Case,
):
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        root = Path(folder)
        write_files(root, {}, case.after)
        assert meets_request(root, case.check) == case.correct
