"""The memory tools in the chat session: when they exist, and a call through ADK."""

import asyncio
from collections.abc import Iterator
from pathlib import Path

import pytest
from google.adk.tools.base_tool import BaseTool
from google.adk.tools.function_tool import FunctionTool

from harness.agent.build import build_agent
from harness.agent.session import ChatSession, Step, _memory_tools
from harness.memory.store import MemoryStore
from harness.tools.memory.tool import make_memory_tools
from harness.tools.plan.tool import PlanState
from tests.fakes import ScriptedLlm, call, reply, text

PROJECT = "aaaaaaaaaaaa"


@pytest.fixture
def store(tmp_path: Path) -> Iterator[MemoryStore]:
    opened = MemoryStore(tmp_path / "memory.db")
    yield opened
    opened.close()


def chat_with(store: MemoryStore, llm: ScriptedLlm) -> ChatSession:
    state = PlanState()
    tools: list[BaseTool] = [
        FunctionTool(function)
        for function in make_memory_tools(store, PROJECT, str).values()
    ]
    return ChatSession(build_agent(llm, tools, "be useful", state), state)


async def steps(chat: ChatSession, message: str) -> list[Step]:
    return [step async for step in chat.send(message)]


def results(found: list[Step]) -> list[dict]:
    return [s.data for s in found if s.kind == "tool_result"]


def test_there_are_no_memory_tools_without_a_store() -> None:
    assert _memory_tools(None, PROJECT, str) is None
    assert _memory_tools(None, None, None) is None


def test_with_a_store_there_are_four_tools(store: MemoryStore) -> None:
    tools = _memory_tools(store, PROJECT, str)

    assert tools is not None
    assert list(tools) == ["remember", "recall", "update", "forget"]


@pytest.mark.parametrize("project", [None, ""])
def test_a_store_needs_the_key_of_the_project(
    store: MemoryStore, project: str | None
) -> None:
    with pytest.raises(ValueError, match="project"):
        _memory_tools(store, project, str)


def test_a_store_needs_a_redact_function(store: MemoryStore) -> None:
    with pytest.raises(ValueError, match="redact"):
        _memory_tools(store, PROJECT, None)


def test_the_model_can_remember_recall_update_and_forget(store: MemoryStore) -> None:
    llm = ScriptedLlm(
        script=[
            reply(call("remember", "c1", note="migrations run with alembic")),
            reply(call("recall", "c2", query="migrations")),
            reply(call("update", "c3", id=1, note="migrations run with alembic up")),
            reply(call("forget", "c4", id=1)),
            reply(text("done")),
        ]
    )

    found = results(asyncio.run(steps(chat_with(store, llm), "learn")))

    assert found[0] == {"id": 1, "text": "migrations run with alembic"}
    assert [note["text"] for note in found[1]["notes"]] == [
        "migrations run with alembic"
    ]
    assert found[2] == {
        "id": 1,
        "updated": True,
        "text": "migrations run with alembic up",
    }
    assert found[3] == {"id": 1, "forgotten": True}
    assert store.get(PROJECT, 1) is None


def test_what_the_model_sends_wrongly_is_an_error_result_and_the_chat_goes_on(
    store: MemoryStore,
) -> None:
    llm = ScriptedLlm(
        script=[
            reply(call("remember", "c1", note=5)),
            reply(call("forget", "c2", id="one")),
            reply(call("recall", "c3", query="x", limit="many")),
            reply(text("sorry")),
        ]
    )

    found = asyncio.run(steps(chat_with(store, llm), "learn"))

    assert all("error" in data for data in results(found))
    assert len(results(found)) == 3
    assert found[-1].kind == "text"
    assert store.count(PROJECT, "project") == 0
