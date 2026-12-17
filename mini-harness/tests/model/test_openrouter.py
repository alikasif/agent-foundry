from types import SimpleNamespace
from typing import Any

import pytest
from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.runnables import RunnableBinding, RunnableConfig
from langchain_core.tools import tool
from langchain_openrouter import ChatOpenRouter
from langchain_openrouter.chat_models import (
    _convert_message_to_dict,
)

from mini_harness.agent.graph import build_agent
from mini_harness.model.openrouter import openrouter_model
from tests.fakes import FakeSave, ScriptedModel, finished_with


@tool
def echo(text: str) -> str:
    """Return the text."""
    return text


@tool
def shout(text: str) -> str:
    """Return the text in capitals."""
    return text.upper()


def test_the_model_is_offered_the_tools(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "dummy-key")

    model = openrouter_model("some/model", [echo, shout])

    assert isinstance(model, RunnableBinding)
    offered = [spec["function"]["name"] for spec in model.kwargs["tools"]]
    assert offered == ["echo", "shout"]


def test_without_tools_the_model_is_not_bound_to_any(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "dummy-key")

    model = openrouter_model("some/model")

    assert isinstance(model, ChatOpenRouter)


def test_filled_in_call_ids_and_names_reach_the_request():
    """The history is converted to the request body with these exact fields."""
    without_ids = AIMessage(
        "",
        tool_calls=[{"type": "tool_call", "name": "echo", "args": {}, "id": None}],
        invalid_tool_calls=[
            {
                "type": "invalid_tool_call",
                "name": None,
                "args": "{",
                "id": None,
                "error": "bad",
            }
        ],
        response_metadata=finished_with("tool_calls"),
    )
    agent = build_agent(
        ScriptedModel([without_ids, "ok"]), [echo], "be brief", FakeSave()
    )
    config: RunnableConfig = {"configurable": {"thread_id": "t"}}

    state = agent.invoke({"messages": [HumanMessage("go")]}, config)

    request = [_convert_message_to_dict(m) for m in state["messages"]]
    [assistant] = [m for m in request if m["role"] == "assistant" and "tool_calls" in m]
    answered = [m["tool_call_id"] for m in request if m["role"] == "tool"]
    asked = [call["id"] for call in assistant["tool_calls"]]
    assert all(asked)
    assert answered == asked
    assert all(call["function"]["name"] for call in assistant["tool_calls"])


class StreamChunk:
    """A stream chunk as the client returns it: something that can dump a dict."""

    def __init__(self, **fields: Any) -> None:
        self.fields = {
            "id": "gen-1",
            "object": "chat.completion.chunk",
            "created": 1,
            "model": "some/model",
            "provider": "SomeProvider",
            **fields,
        }

    def model_dump(self, by_alias: bool = False) -> dict[str, Any]:
        return self.fields


def delta(content: dict[str, Any], finish_reason: str | None = None) -> dict[str, Any]:
    return {"index": 0, "delta": content, "finish_reason": finish_reason}


def start_of_echo_call() -> dict[str, Any]:
    function = {"name": "echo", "arguments": ""}
    return {"tool_calls": [{"index": 0, "id": "c1", "function": function}]}


def echo_arguments() -> dict[str, Any]:
    return {"tool_calls": [{"index": 0, "function": {"arguments": '{"text": "hi"}'}}]}


USAGE = {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}


@pytest.mark.parametrize(
    "last_chunk",
    [
        StreamChunk(choices=[], usage=USAGE),
        StreamChunk(choices=[delta({}, "tool_calls")], usage=USAGE),
    ],
    ids=["usage only", "finish reason repeated"],
)
def test_a_stream_that_repeats_the_finish_reason_still_ends_with_one(
    last_chunk: StreamChunk, monkeypatch: pytest.MonkeyPatch
):
    """Merging joins strings, so a repeated reason could become tool_callstool_calls."""
    monkeypatch.setenv("OPENROUTER_API_KEY", "dummy-key")
    chunks = [
        StreamChunk(choices=[delta({"role": "assistant", "content": ""})]),
        StreamChunk(choices=[delta(start_of_echo_call())]),
        StreamChunk(choices=[delta(echo_arguments())]),
        StreamChunk(choices=[delta({}, "tool_calls")]),
        last_chunk,
    ]
    model = ChatOpenRouter(model="some/model", streaming=True)
    client = SimpleNamespace(chat=SimpleNamespace(send=lambda **_: iter(chunks)))
    monkeypatch.setattr(model, "client", client)

    reply = model.invoke("go")

    assert reply.response_metadata["finish_reason"] == "tool_calls"
    assert [call["args"] for call in reply.tool_calls] == [{"text": "hi"}]


def test_the_request_carries_the_stop_sequences_when_given(
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setenv("OPENROUTER_API_KEY", "dummy-key")

    model = openrouter_model("some/model", stop=["\n<execution>"])

    assert isinstance(model, RunnableBinding)
    assert model.kwargs["stop"] == ["\n<execution>"]


def test_stop_sequences_and_tools_are_both_sent(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "dummy-key")

    model = openrouter_model("some/model", [echo], stop=["END"])

    assert isinstance(model, RunnableBinding)
    assert model.kwargs["stop"] == ["END"]
    assert [spec["function"]["name"] for spec in model.kwargs["tools"]] == ["echo"]


def test_no_stop_sequences_are_sent_unless_given(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "dummy-key")

    with_tools = openrouter_model("some/model", [echo])

    assert isinstance(with_tools, RunnableBinding)
    assert "stop" not in with_tools.kwargs
    assert isinstance(openrouter_model("some/model"), ChatOpenRouter)
