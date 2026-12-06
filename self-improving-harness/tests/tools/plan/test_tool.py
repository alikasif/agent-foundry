import asyncio
from pathlib import Path

import pytest

from harness.tools.plan.tool import PlanState, check_gate, make_plan

REFUSAL = {"error": "Call plan first: say what you understood and list the steps."}


def plan(state: PlanState, understanding: str, steps: list[str], done: int = 0) -> dict:
    return asyncio.run(make_plan(state)(understanding, steps, done))


def test_a_new_state_has_no_plan() -> None:
    assert PlanState().planned is False


@pytest.mark.parametrize("name", ["bash", "python"])
def test_gate_blocks_until_planned_and_again_after_reset(name: str) -> None:
    state = PlanState()
    assert check_gate(state, name) == REFUSAL

    plan(state, "fix the bug", ["read", "fix"])
    assert check_gate(state, name) is None

    state.reset()
    assert state.planned is False
    assert check_gate(state, name) == REFUSAL


def test_reset_clears_only_the_flag() -> None:
    state = PlanState()
    plan(state, "fix the bug", ["read", "fix"], done=1)

    state.reset()

    assert (state.understanding, state.steps, state.done) == (
        "fix the bug",
        ["read", "fix"],
        1,
    )


def test_clear_forgets_everything() -> None:
    state = PlanState()
    plan(state, "fix the bug", ["read", "fix"], done=1)

    state.clear()

    assert state.planned is False
    assert (state.understanding, state.steps, state.done) == ("", [], 0)
    assert state.text() == ""


def test_gate_never_blocks_plan() -> None:
    assert check_gate(PlanState(), "plan") is None


def test_numbered_steps_with_finished_ones_marked() -> None:
    reply = plan(PlanState(), "fix the bug", ["read", "fix", "test"], done=1)

    assert reply == {"plan": "1. [x] read\n2. [ ] fix\n3. [ ] test"}


@pytest.mark.parametrize("done", [0, 2])
def test_done_may_be_anything_from_none_to_all(done: int) -> None:
    state = PlanState()

    assert "error" not in plan(state, "u", ["a", "b"], done)
    assert state.planned is True


@pytest.mark.parametrize(
    ("understanding", "steps", "done"),
    [
        ("", ["a"], 0),
        ("  \n", ["a"], 0),
        ("u", [], 0),
        ("u", ["a"], -1),
        ("u", ["a"], 2),
    ],
)
def test_an_invalid_plan_records_nothing(
    understanding: str, steps: list[str], done: int
) -> None:
    state = PlanState()

    reply = plan(state, understanding, steps, done)

    assert list(reply) == ["error"]
    assert state.planned is False
    assert check_gate(state, "bash") == REFUSAL


@pytest.mark.parametrize(
    ("understanding", "steps", "done"),
    [
        (None, ["a"], 0),
        (3, ["a"], 0),
        ("u", '["read", "fix"]', 0),
        ("u", None, 0),
        ("u", ("a",), 0),
        ("u", {"a": 1}, 0),
        ("u", ["a", 2], 0),
        ("u", ["a", None], 0),
        ("u", ["a", ""], 0),
        ("u", ["  "], 0),
        ("u", ["a"], "1"),
        ("u", ["a"], 1.0),
        ("u", ["a"], None),
        ("u", ["a"], True),
    ],
)
def test_a_wrongly_typed_plan_records_nothing(
    understanding: object, steps: object, done: object
) -> None:
    state = PlanState()

    reply = asyncio.run(make_plan(state)(understanding, steps, done))

    assert list(reply) == ["error"]
    assert state.planned is False
    assert state.steps == []


def test_text_is_the_understanding_and_the_checklist() -> None:
    state = PlanState()
    assert state.text() == ""

    plan(state, "fix the bug", ["read", "fix"], done=1)

    assert state.text() == "fix the bug\n\n1. [x] read\n2. [ ] fix"


@pytest.mark.parametrize(("done", "open_"), [(0, True), (1, True), (2, False)])
def test_unfinished_while_steps_remain(done: int, open_: bool) -> None:
    state = PlanState()
    assert state.unfinished is False

    plan(state, "u", ["a", "b"], done)

    assert state.unfinished is open_


def test_every_plan_call_rewrites_the_file(tmp_path: Path) -> None:
    path = tmp_path / "plan.md"
    state = PlanState(path)

    plan(state, "fix the bug", ["read", "fix"])
    assert path.read_text(encoding="utf-8") == (
        "# Plan\n\nfix the bug\n\n- [ ] read\n- [ ] fix\n"
    )

    plan(state, "fix the bug", ["read", "fix"], done=1)
    assert path.read_text(encoding="utf-8") == (
        "# Plan\n\nfix the bug\n\n- [x] read\n- [ ] fix\n"
    )


def test_an_invalid_plan_leaves_the_file_alone(tmp_path: Path) -> None:
    path = tmp_path / "plan.md"
    state = PlanState(path)

    plan(state, "", ["a"])

    assert not path.exists()


def test_a_state_without_a_path_writes_nothing(tmp_path: Path) -> None:
    reply = plan(PlanState(), "u", ["a"])

    assert list(reply) == ["plan"]
    assert list(tmp_path.iterdir()) == []


def test_a_failed_write_is_one_line_in_the_result_and_the_plan_counts(
    tmp_path: Path,
) -> None:
    (tmp_path / "plan.md").mkdir()  # cannot be written as a file
    state = PlanState(tmp_path / "plan.md")

    reply = plan(state, "u", ["a", "b"])

    assert reply["plan"] == "1. [ ] a\n2. [ ] b"
    assert reply["warning"].startswith("plan.md was not saved: ")
    assert "\n" not in reply["warning"]
    assert state.planned is True
    assert check_gate(state, "bash") is None


def test_the_file_holds_braces_and_non_ascii_as_they_are(tmp_path: Path) -> None:
    state = PlanState(tmp_path / "plan.md")

    plan(state, "use {x} café", ["a {b}"])

    text = (tmp_path / "plan.md").read_text(encoding="utf-8")
    assert "use {x} café" in text
    assert "- [ ] a {b}" in text
