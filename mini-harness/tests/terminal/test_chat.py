import pytest
from langchain_core.messages import AIMessage

from mini_harness.agent.graph import build_agent
from mini_harness.terminal.chat import chat, run_turn
from tests.fakes import ScriptedModel, StreamingModel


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
    agent = build_agent(ScriptedModel(["hi there"]), "be brief")

    run_turn(agent, "hello")

    assert capsys.readouterr().out == "hi there\n"


def test_whitespace_reply_is_reported(capsys: pytest.CaptureFixture[str]):
    agent = build_agent(ScriptedModel(["  \n"]), "be brief")

    run_turn(agent, "hello")

    assert "(no reply)" in capsys.readouterr().out


def test_empty_reply_is_reported(capsys: pytest.CaptureFixture[str]):
    agent = build_agent(ScriptedModel([""]), "be brief")

    run_turn(agent, "hello")

    assert "(no reply)" in capsys.readouterr().out


def test_chat_stops_on_exit(monkeypatch: pytest.MonkeyPatch):
    model = ScriptedModel(["hi"])
    type_lines(monkeypatch, ["hello", "exit", "never asked"])

    chat(build_agent(model, "be brief"))

    assert len(model.received) == 1


def test_chat_stops_at_end_of_input(monkeypatch: pytest.MonkeyPatch):
    model = ScriptedModel(["hi"])
    type_lines(monkeypatch, ["hello"])

    chat(build_agent(model, "be brief"))

    assert len(model.received) == 1


def test_streamed_reply_is_printed_once(capsys: pytest.CaptureFixture[str]):
    model = StreamingModel(
        messages=iter([AIMessage("hello streaming world")]), streaming=True
    )

    run_turn(build_agent(model, "be brief"), "hi")

    assert capsys.readouterr().out == "hello streaming world\n"


def test_each_streamed_reply_is_printed_once(capsys: pytest.CaptureFixture[str]):
    model = StreamingModel(
        messages=iter([AIMessage("first answer"), AIMessage("second answer")]),
        streaming=True,
    )
    agent = build_agent(model, "be brief")

    run_turn(agent, "one")
    run_turn(agent, "two")

    assert capsys.readouterr().out == "first answer\nsecond answer\n"
