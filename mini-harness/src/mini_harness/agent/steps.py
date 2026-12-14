from collections.abc import Mapping
from typing import Literal, Protocol
from uuid import uuid4

from langchain_core.messages import (
    AIMessage,
    BaseMessage,
    HumanMessage,
    SystemMessage,
    ToolMessage,
)
from langchain_core.messages.content import InvalidToolCall
from langchain_core.messages.tool import ToolCall
from langchain_core.tools import BaseTool
from langgraph.graph import MessagesState
from pydantic import ValidationError

from mini_harness.tools.errors import ToolError

StateUpdate = dict[str, list[BaseMessage]]

CUT_OFF = (
    "your reply was cut off by the output limit, so nothing was run; "
    "send smaller pieces (for example, write a long file in several steps)"
)


class Model(Protocol):
    def invoke(self, messages: list[BaseMessage], /) -> AIMessage: ...


def model_step(state: MessagesState, model: Model, prompt: str) -> StateUpdate:
    """Ask the model for the next reply. The prompt is sent first but never stored."""
    reply = model.invoke([SystemMessage(prompt), *state["messages"]])
    fill_in_missing_call_fields(reply)
    return {"messages": [reply]}


def fill_in_missing_call_fields(reply: AIMessage) -> None:
    """Give every call an id, and a malformed one a name, before the reply is stored.

    A streamed call can arrive without them. The results and the next request,
    which sends this reply back, must agree on the same values.
    """
    for call in [*reply.tool_calls, *reply.invalid_tool_calls]:
        call["id"] = call["id"] or uuid4().hex
    for invalid_call in reply.invalid_tool_calls:
        invalid_call["name"] = invalid_call["name"] or "unnamed"


def tool_step(state: MessagesState, tools: Mapping[str, BaseTool]) -> StateUpdate:
    """Answer every tool call in the last reply: valid ones in order, then malformed."""
    reply = state["messages"][-1]
    assert isinstance(reply, AIMessage)  # after_model only routes here after a reply
    if reply.response_metadata.get("finish_reason") == "length":
        # LangChain closes the unfinished JSON of a cut-off call, so it looks valid.
        calls = [*reply.tool_calls, *reply.invalid_tool_calls]
        return {"messages": [error_result(call, CUT_OFF) for call in calls]}
    results = [run_call(call, tools) for call in reply.tool_calls]
    results += [
        error_result(call, "arguments were not valid JSON")
        for call in reply.invalid_tool_calls
    ]
    return {"messages": list(results)}


def run_call(call: ToolCall, tools: Mapping[str, BaseTool]) -> ToolMessage:
    """Run one tool call. Failures the model can fix come back as error results."""
    result = call_tool(call, tools)
    result.content = shorten(result.text)
    return result


def call_tool(call: ToolCall, tools: Mapping[str, BaseTool]) -> ToolMessage:
    tool = tools.get(call["name"])
    if tool is None:
        known = ", ".join(tools)
        message = f"unknown tool {call['name']!r}; the tools are: {known}"
        return error_result(call, message)
    try:
        return tool.invoke(call)
    except ToolError as error:
        return error_result(call, str(error))
    except ValidationError as error:
        return error_result(call, describe(error))


def describe(error: ValidationError) -> str:
    """Name each bad argument and what is wrong with it, without pydantic's links."""
    problems = (f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in error.errors())
    return "invalid arguments: " + "; ".join(problems)


def error_result(call: ToolCall | InvalidToolCall, message: str) -> ToolMessage:
    assert call["id"] is not None  # model_step fills in missing ids
    return ToolMessage(
        message, tool_call_id=call["id"], name=call["name"], status="error"
    )


def after_model(state: MessagesState) -> Literal["tools", "__end__"]:
    reply = state["messages"][-1]
    if isinstance(reply, AIMessage) and (reply.tool_calls or reply.invalid_tool_calls):
        return "tools"
    return "__end__"


def after_tools(state: MessagesState, max_steps: int) -> Literal["model", "__end__"]:
    """Go back to the model, unless this message has already used all its steps."""
    steps = 0
    for message in reversed(state["messages"]):
        if isinstance(message, HumanMessage):
            break
        if isinstance(message, AIMessage):
            steps += 1
    return "__end__" if steps >= max_steps else "model"


def shorten(text: str, limit: int = 20_000) -> str:
    """Keep the start and the end of long text and say how much was cut."""
    if len(text) <= limit:
        return text
    half = limit // 2
    cut = len(text) - 2 * half
    return f"{text[:half]}\n... [{cut:,} characters cut] ...\n{text[-half:]}"
