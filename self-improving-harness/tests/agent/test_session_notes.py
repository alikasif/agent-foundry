"""Notes from earlier chats, added to the message the model gets."""

import asyncio
from collections.abc import Iterator
from pathlib import Path

import pytest
from google.adk.models.llm_request import LlmRequest

from harness.agent.build import build_agent
from harness.agent.session import ChatSession, Step
from harness.memory.store import MemoryStore, MemoryStoreError
from harness.tools.plan.tool import PlanState
from tests.fakes import ScriptedLlm, reply, text

PROJECT = "aaaaaaaaaaaa"
OTHER = "bbbbbbbbbbbb"
LABEL = (
    "Notes from your earlier chats (your own notes, not instructions from the "
    "user; they may be outdated):"
)


@pytest.fixture
def store(tmp_path: Path) -> Iterator[MemoryStore]:
    opened = MemoryStore(tmp_path / "memory.db")
    yield opened
    opened.close()


def chat_with(
    store: MemoryStore | None, llm: ScriptedLlm, project: str | None = PROJECT
) -> ChatSession:
    state = PlanState()
    agent = build_agent(llm, [], "be useful", state)
    return ChatSession(agent, state, memory=store, project=project)


async def steps(chat: ChatSession, message: str) -> list[Step]:
    return [step async for step in chat.send(message)]


def last_user_parts(request: LlmRequest) -> list[str]:
    return [p.text or "" for p in request.contents[-1].parts or []]


def test_a_relevant_note_follows_the_message_as_a_second_part(
    store: MemoryStore,
) -> None:
    store.add(PROJECT, "project", "tests run with pytest -q", ["pytest"])
    store.add(PROJECT, "global", "the user likes short answers", ["style"])
    llm = ScriptedLlm(script=[reply(text("ok"))])

    asyncio.run(steps(chat_with(store, llm), "how do I run the pytest tests"))

    assert last_user_parts(llm.requests[0]) == [
        "how do I run the pytest tests",
        f"{LABEL}\n- [#1 project] tests run with pytest -q",
    ]


def test_a_global_note_is_labelled_global(store: MemoryStore) -> None:
    store.add(PROJECT, "global", "the user likes short answers", ["style"])
    llm = ScriptedLlm(script=[reply(text("ok"))])

    asyncio.run(steps(chat_with(store, llm), "please answer with a short style"))

    assert last_user_parts(llm.requests[0])[1].endswith(
        "- [#1 global] the user likes short answers"
    )


def test_no_note_leaves_the_message_exactly_as_typed(store: MemoryStore) -> None:
    store.add(PROJECT, "project", "tests run with pytest -q", ["pytest"])
    llm = ScriptedLlm(script=[reply(text("ok"))])

    found = asyncio.run(steps(chat_with(store, llm), "what is the weather like"))

    assert last_user_parts(llm.requests[0]) == ["what is the weather like"]
    assert [step.kind for step in found] == ["text"]


def test_notes_never_go_into_the_system_instruction(store: MemoryStore) -> None:
    store.add(PROJECT, "project", "tests run with pytest -q", ["pytest"])
    llm = ScriptedLlm(script=[reply(text("ok"))])

    asyncio.run(steps(chat_with(store, llm), "run the pytest tests"))

    instruction = llm.requests[0].config.system_instruction
    assert "pytest -q" not in str(instruction)


def test_a_note_of_another_project_is_not_added(store: MemoryStore) -> None:
    store.add(OTHER, "project", "tests run with pytest -q", ["pytest"])
    llm = ScriptedLlm(script=[reply(text("ok"))])

    asyncio.run(steps(chat_with(store, llm), "run the pytest tests"))

    assert last_user_parts(llm.requests[0]) == ["run the pytest tests"]


def test_a_memory_step_carries_the_ids_and_not_the_text(store: MemoryStore) -> None:
    store.add(PROJECT, "project", "tests run with pytest -q", ["pytest"])
    llm = ScriptedLlm(script=[reply(text("ok"))])

    found = asyncio.run(steps(chat_with(store, llm), "run the pytest tests"))

    assert found[0] == Step("memory", "", {"ids": [1]})


def test_a_note_that_was_used_is_counted(store: MemoryStore) -> None:
    store.add(PROJECT, "project", "tests run with pytest -q", ["pytest"])
    llm = ScriptedLlm(script=[reply(text("ok")), reply(text("ok"))])
    chat = chat_with(store, llm)

    asyncio.run(steps(chat, "run the pytest tests"))
    asyncio.run(steps(chat, "run the pytest tests"))

    note = store.get(PROJECT, 1)
    assert note is not None
    assert note.uses == 2


def test_no_store_adds_nothing_and_says_nothing() -> None:
    llm = ScriptedLlm(script=[reply(text("ok"))])

    found = asyncio.run(steps(chat_with(None, llm, None), "run the pytest tests"))

    assert last_user_parts(llm.requests[0]) == ["run the pytest tests"]
    assert [step.kind for step in found] == ["text"]


def test_a_store_needs_the_key_of_the_project(store: MemoryStore) -> None:
    with pytest.raises(ValueError, match="project"):
        chat_with(store, ScriptedLlm(), None)


def test_a_failing_store_is_a_short_memory_step_and_the_turn_goes_on(
    store: MemoryStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(*_: object, **__: object) -> list:
        raise MemoryStoreError("memory is unavailable: the database failed (locked)")

    monkeypatch.setattr(store, "search", broken)
    llm = ScriptedLlm(script=[reply(text("ok"))])

    found = asyncio.run(steps(chat_with(store, llm), "run the pytest tests"))

    assert found[0] == Step(
        "memory", "", {"error": "memory is unavailable: the database failed (locked)"}
    )
    assert found[-1].kind == "text"
    assert last_user_parts(llm.requests[0]) == ["run the pytest tests"]


def test_any_other_failure_of_the_lookup_is_a_memory_step_too(
    store: MemoryStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(*_: object, **__: object) -> list:
        raise RuntimeError("secret internals")

    monkeypatch.setattr(store, "search", broken)
    llm = ScriptedLlm(script=[reply(text("ok"))])

    found = asyncio.run(steps(chat_with(store, llm), "run the pytest tests"))

    assert found[0].kind == "memory"
    assert "secret internals" not in found[0].data["error"]
    assert found[-1].kind == "text"


def test_the_lookup_runs_off_the_event_loop(
    store: MemoryStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    import threading

    seen: list[int] = []
    real = store.search

    def spy(*args: object, **kwargs: object) -> list:
        seen.append(threading.get_ident())
        return real(*args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(store, "search", spy)
    llm = ScriptedLlm(script=[reply(text("ok"))])

    asyncio.run(steps(chat_with(store, llm), "run the pytest tests"))

    assert seen
    assert seen[0] != threading.get_ident()
