import asyncio

import pytest

from harness.tools.ask.tool import Asked, AskState, make_ask_user


def test_ask_user_outside_a_goal_only_says_so() -> None:
    state = AskState()

    reply = asyncio.run(make_ask_user(state)("the check is wrong"))

    assert "goal mode" in reply["error"]
    state.start()
    assert state.take() is None


def test_ask_user_in_a_round_records_and_says_stop() -> None:
    state = AskState()
    state.start()

    reply = asyncio.run(make_ask_user(state)("the tests need make", "make test"))

    assert "stop now" in reply["asked"]
    assert state.take() == Asked("the tests need make", "make test")
    assert "error" in asyncio.run(make_ask_user(state)("again"))  # the round is over


@pytest.mark.parametrize("new_check", ["", "  \n"])
def test_a_blank_new_check_is_no_new_check(new_check: str) -> None:
    state = AskState()
    state.start()

    asyncio.run(make_ask_user(state)("r", new_check))

    assert state.take() == Asked("r", None)


@pytest.mark.parametrize("args", [("",), (None,), ("r", 5)])
def test_ask_user_refuses_junk(args: tuple) -> None:
    state = AskState()
    state.start()

    reply = asyncio.run(make_ask_user(state)(*args))

    assert "error" in reply
    assert state.take() is None
