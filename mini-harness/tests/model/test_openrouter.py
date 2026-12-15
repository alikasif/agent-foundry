import pytest
from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.runnables import RunnableBinding, RunnableConfig
from langchain_core.tools import tool
from langchain_openrouter.chat_models import (
    _convert_message_to_dict,  # pyright: ignore[reportPrivateUsage]
)

from mini_harness.agent.graph import build_agent
from mini_harness.model.openrouter import openrouter_model
from tests.fakes import ScriptedModel, finished_with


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
    agent = build_agent(ScriptedModel([without_ids, "ok"]), [echo], "be brief")
    config: RunnableConfig = {"configurable": {"thread_id": "t"}}

    state = agent.invoke({"messages": [HumanMessage("go")]}, config)

    request = [_convert_message_to_dict(m) for m in state["messages"]]
    [assistant] = [m for m in request if m["role"] == "assistant" and "tool_calls" in m]
    answered = [m["tool_call_id"] for m in request if m["role"] == "tool"]
    asked = [call["id"] for call in assistant["tool_calls"]]
    assert all(asked)
    assert answered == asked
    assert all(call["function"]["name"] for call in assistant["tool_calls"])
