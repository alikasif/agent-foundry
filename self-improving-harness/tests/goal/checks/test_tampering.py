from harness.goal.checks.tampering import changed_tests


def test_changed_tests_are_picked_out() -> None:
    paths = [
        "src/a.py",
        "tests/x.py",
        "pkg/test_a.py",
        "a_test.go",
        "conftest.py",
        "latest.py",
        "contest/a.py",
    ]

    assert changed_tests(paths) == [
        "tests/x.py",
        "pkg/test_a.py",
        "a_test.go",
        "conftest.py",
    ]
