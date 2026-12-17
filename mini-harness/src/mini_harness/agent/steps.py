from collections.abc import Callable, Mapping
from typing import Any, Literal, Protocol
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

from mini_harness.agent.text import clean_text
from mini_harness.tools.errors import ToolError

StateUpdate = dict[str, list[BaseMessage]]
# Saves a long text for the model to read later, and returns its path in the
# workspace. Raises OSError if it cannot.
Save = Callable[[str], str]
RESULT_LIMIT = 20_000  # characters of a result the model is shown

CUT_OFF = (
    "your reply was cut off by the output limit, so nothing was run; "
    "send smaller pieces (for example, write a long file in several steps)"
)
ENDED_EARLY = (
    "your reply ended unexpectedly (finish reason: {reason}), so nothing was run; "
    "send the calls again"
)
RUNNABLE = {"tool_calls", "stop"}


class Model(Protocol):
    def invoke(self, messages: list[BaseMessage], /) -> AIMessage: ...


def model_step(state: MessagesState, model: Model, prompt: str) -> StateUpdate:
    """Ask the model for the next reply. The prompt is sent first but never stored."""
    reply = model.invoke([SystemMessage(prompt), *state["messages"]])
    fill_in_missing_call_fields(reply)
    clean_reply(reply)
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


def clean_reply(reply: AIMessage) -> None:
    """Replace lone surrogates in everything the provider may have put in a reply.

    Left in, they can crash the checkpointer (as dict keys) or make the provider
    reject the history. Reasoning is sent back with the reply, so it is cleaned too.
    """
    reply.content = clean_nested(reply.content)
    reply.additional_kwargs = clean_nested(reply.additional_kwargs)
    reply.response_metadata = clean_nested(reply.response_metadata)
    reply.tool_calls = clean_nested(reply.tool_calls)
    reply.invalid_tool_calls = clean_nested(reply.invalid_tool_calls)


def clean_nested(value: Any) -> Any:
    """Clean every string in nested lists and dicts, dict keys included."""
    if isinstance(value, str):
        return clean_text(value)
    if isinstance(value, list):
        return [clean_nested(item) for item in value]
    if isinstance(value, dict):
        return {clean_nested(key): clean_nested(item) for key, item in value.items()}
    return value


def tool_step(
    state: MessagesState, tools: Mapping[str, BaseTool], save: Save
) -> StateUpdate:
    """Answer every tool call in the last reply: valid ones in order, then malformed."""
    reply = state["messages"][-1]
    assert isinstance(reply, AIMessage)  # after_model only routes here after a reply
    if reason := unfinished(reply):
        # LangChain closes the unfinished JSON of a call that was cut off, so it
        # looks valid. A reply that ended any other way may be unfinished too.
        calls = [*reply.tool_calls, *reply.invalid_tool_calls]
        return {"messages": [error_result(call, reason) for call in calls]}
    results = [run_call(call, tools, save) for call in reply.tool_calls]
    results += [
        error_result(call, "arguments were not valid JSON")
        for call in reply.invalid_tool_calls
    ]
    return {"messages": list(results)}


def unfinished(reply: AIMessage) -> str | None:
    """Why nothing in this reply may be run, or None when the reply is complete."""
    finish_reason = reply.response_metadata.get("finish_reason")
    if finish_reason in RUNNABLE:
        return None
    if finish_reason == "length":
        return CUT_OFF
    return ENDED_EARLY.format(reason=finish_reason)


def run_call(call: ToolCall, tools: Mapping[str, BaseTool], save: Save) -> ToolMessage:
    """Run one tool call. Failures the model can fix come back as error results."""
    result = call_tool(call, tools)
    result.content = cut(clean_text(result.text), RESULT_LIMIT, save)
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


def cut(text: str, limit: int, save: Save) -> str:
    """Keep the start and the end of long text, and save the whole text to a file.

    The model is told the path, so it can read the middle. If saving fails, the
    text is only shortened.
    """
    if len(text) <= limit:
        return text
    try:
        path = save(text)
    except OSError:
        return shorten(text, limit)
    return keep_ends(text, limit, path)


def shorten(text: str, limit: int = RESULT_LIMIT) -> str:
    """Keep the start and the end of long text and say how much was cut."""
    return text if len(text) <= limit else keep_ends(text, limit)


def keep_ends(text: str, limit: int, saved_at: str | None = None) -> str:
    """The first and last halves of `limit` characters, and a note in between."""
    half = limit // 2
    cut_count = len(text) - 2 * half
    where = f"; the full text is in {saved_at}" if saved_at else ""
    return (
        f"{text[:half]}\n... [{cut_count:,} characters cut{where}] ...\n{text[-half:]}"
    )
