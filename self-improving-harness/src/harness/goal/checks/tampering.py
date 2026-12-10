"""The agent can make a check pass by weakening the tests, so changes to them show."""

from collections.abc import Iterable
from pathlib import PurePosixPath


def changed_tests(paths: Iterable[str]) -> list[str]:
    """The paths that look like tests."""
    return [path for path in paths if _is_test(PurePosixPath(path))]


def _is_test(path: PurePosixPath) -> bool:
    return (
        not {"tests", "test"}.isdisjoint(path.parts[:-1])
        or path.name.startswith("test_")
        or path.stem.endswith("_test")
        or path.name == "conftest.py"
    )
