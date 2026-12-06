import os
from pathlib import Path

import pytest

from harness.memory.keys import project_key


def test_the_key_is_short_and_stable(tmp_path: Path) -> None:
    key = project_key(tmp_path)

    assert key == project_key(tmp_path)
    assert len(key) == 12
    assert all(char in "0123456789abcdef" for char in key)


def test_two_folders_have_two_keys(tmp_path: Path) -> None:
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()

    assert project_key(tmp_path / "a") != project_key(tmp_path / "b")


def test_a_path_with_dots_has_the_key_of_the_resolved_folder(tmp_path: Path) -> None:
    (tmp_path / "a").mkdir()

    assert project_key(tmp_path / "a" / ".." / "a") == project_key(tmp_path / "a")


@pytest.mark.skipif(os.name != "nt", reason="paths are case-folded on Windows only")
def test_on_windows_the_case_of_the_path_does_not_matter(tmp_path: Path) -> None:
    (tmp_path / "Work").mkdir()

    assert project_key(tmp_path / "Work") == project_key(tmp_path / "WORK")
