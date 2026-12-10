import asyncio

import pytest

from harness.tools.propose.tool import ProposalState, make_propose


def test_a_proposal_is_recorded_once() -> None:
    state = ProposalState()

    reply = asyncio.run(make_propose(state)("fix", ["a", "b"], "pytest -q", "x" * 3000))

    assert "error" not in reply
    found = state.take()
    assert found is not None
    assert found.steps == ("a", "b") and len(found.findings) == 2000
    assert state.take() is None


@pytest.mark.parametrize(
    "args",
    [
        ("", ["a"], "c"),
        ("u", [], "c"),
        ("u", "a", "c"),
        ("u", [1], "c"),
        ("u", ["a"], None),
        ("u", ["a"], ["c"]),
        (5, ["a"], "c"),
    ],
)
def test_junk_is_refused_and_not_recorded(args: tuple) -> None:
    state = ProposalState()

    reply = asyncio.run(make_propose(state)(*args))

    assert "error" in reply
    assert state.take() is None


def test_a_blank_check_is_allowed() -> None:
    state = ProposalState()

    reply = asyncio.run(make_propose(state)("u", ["a"], ""))

    assert "error" not in reply
    found = state.take()
    assert found is not None
    assert found.check == ""
