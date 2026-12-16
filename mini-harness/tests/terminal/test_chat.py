import pytest
from langchain_core.messages import AIMessage
from langchain_core.tools import tool

from mini_harness.agent.graph import build_agent
from mini_harness.codeact.graph import build_code_agent
from mini_harness.sandbox.base import CodeResult
from mini_harness.terminal.chat import chat, run_turn
from tests.fakes import (
    FakeCodeSession,
    ScriptedModel,
    StreamingModel,
    call_tools,
    ends_normally,
)


def type_lines(monkeypatch: pytest.MonkeyPatch, lines: list[str]) -> None:
    """Make input() return the given lines, then raise EOFError like a closed pipe."""
    remaining = iter(lines)

    def fake_input(prompt: str = "") -> str:
        try:
            return next(remaining)
        except StopIteration:
            raise EOFError from None

    monkeypatch.setattr("builtins.input", fake_input)


def test_turn_prints_the_reply(capsys: pytest.CaptureFixture[str]):
    agent = build_agent(ScriptedModel(["hi there"]), [], "be brief")

    run_turn(agent, "hello")

    assert capsys.readouterr().out == "hi there\n"


def test_whitespace_reply_is_reported(capsys: pytest.CaptureFixture[str]):
    agent = build_agent(ScriptedModel(["  \n"]), [], "be brief")

    run_turn(agent, "hello")

    assert "(no reply)" in capsys.readouterr().out


def test_empty_reply_is_reported(capsys: pytest.CaptureFixture[str]):
    agent = build_agent(ScriptedModel([""]), [], "be brief")

    run_turn(agent, "hello")

    assert "(no reply)" in capsys.readouterr().out


def test_chat_stops_on_exit(monkeypatch: pytest.MonkeyPatch):
    model = ScriptedModel(["hi"])
    type_lines(monkeypatch, ["hello", "exit", "never asked"])

    chat(build_agent(model, [], "be brief"))

    assert len(model.received) == 1


def test_chat_stops_at_end_of_input(monkeypatch: pytest.MonkeyPatch):
    model = ScriptedModel(["hi"])
    type_lines(monkeypatch, ["hello"])

    chat(build_agent(model, [], "be brief"))

    assert len(model.received) == 1


def test_streamed_reply_is_printed_once(capsys: pytest.CaptureFixture[str]):
    model = StreamingModel(
        messages=iter([AIMessage("hello streaming world")]), streaming=True
    )

    run_turn(build_agent(model, [], "be brief"), "hi")

    assert capsys.readouterr().out == "hello streaming world\n"


def test_each_streamed_reply_is_printed_once(capsys: pytest.CaptureFixture[str]):
    model = StreamingModel(
        messages=iter([AIMessage("first answer"), AIMessage("second answer")]),
        streaming=True,
    )
    agent = build_agent(model, [], "be brief")

    run_turn(agent, "one")
    run_turn(agent, "two")

    assert capsys.readouterr().out == "first answer\nsecond answer\n"


@tool
def echo(text: str) -> str:
    """Return the text."""
    return text


def test_tool_steps_and_the_answer_are_printed(capsys: pytest.CaptureFixture[str]):
    model = ScriptedModel([call_tools(("echo", {"text": "hi"})), "all done"])

    run_turn(build_agent(model, [echo], "be brief"), "go")

    assert capsys.readouterr().out == (
        "[step 1] echo  text=hi\n         hi\nall done\n"
    )


def test_failed_tool_calls_are_shown_as_errors(capsys: pytest.CaptureFixture[str]):
    model = ScriptedModel([call_tools(("nope", {})), "ok"])

    run_turn(build_agent(model, [echo], "be brief"), "go")

    assert "error: " in capsys.readouterr().out


def test_hitting_the_step_limit_is_announced(capsys: pytest.CaptureFixture[str]):
    model = ScriptedModel([call_tools(("echo", {"text": "again"})) for _ in range(5)])
    agent = build_agent(model, [echo], "be brief", max_steps=2)

    run_turn(agent, "go")

    assert "step limit reached" in capsys.readouterr().out


def test_no_limit_notice_when_the_agent_answers(capsys: pytest.CaptureFixture[str]):
    model = ScriptedModel([call_tools(("echo", {"text": "hi"})), "all done"])

    run_turn(build_agent(model, [echo], "be brief", max_steps=2), "go")

    assert "step limit" not in capsys.readouterr().out


def test_a_code_loop_cut_short_by_the_step_limit_is_announced(
    capsys: pytest.CaptureFixture[str],
):
    blocks = [ends_normally("Again.\n```python run\npass\n```") for _ in range(5)]
    model = ScriptedModel([*blocks])
    session = FakeCodeSession([CodeResult("", "", None) for _ in range(5)])
    agent = build_code_agent(model, session, "be brief", max_steps=2)

    run_turn(agent, "go")

    assert "step limit reached" in capsys.readouterr().out


def test_no_limit_notice_when_the_code_loop_answers(
    capsys: pytest.CaptureFixture[str],
):
    block = ends_normally("Now.\n```python run\npass\n```")
    model = ScriptedModel([block, ends_normally("all done")])
    session = FakeCodeSession([CodeResult("", "", None)])

    run_turn(build_code_agent(model, session, "be brief", max_steps=2), "go")

    assert "step limit" not in capsys.readouterr().out
