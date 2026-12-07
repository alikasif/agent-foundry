"""Memory in the chat: its lines on screen, ``/memory``, ``/forget N``."""

from collections.abc import Iterator
from pathlib import Path

import pytest

from harness.agent.session import Step
from harness.chat.render import MARK
from harness.memory.store import MemoryStore
from tests.chat.fakes import FakeSessions, chat_with

PROJECT = "aaaaaaaaaaaa"


@pytest.fixture
def store(tmp_path: Path) -> Iterator[MemoryStore]:
    opened = MemoryStore(tmp_path / "memory.db")
    yield opened
    opened.close()


def test_help_lists_the_memory_commands(source: Path, folder: Path) -> None:
    out, _ = chat_with(FakeSessions(source, folder), "/help")

    assert "/memory" in out
    assert "/forget" in out


def test_memory_without_a_store(source: Path, folder: Path) -> None:
    out, _ = chat_with(FakeSessions(source, folder), "/memory", "/forget 1")

    assert out.count(f"{MARK}memory is not available") == 2


def test_memory_lists_and_forget_deletes(
    source: Path, folder: Path, store: MemoryStore
) -> None:
    store.add(PROJECT, "project", "tests run with pytest -q", ["pytest"])
    store.add(PROJECT, "global", "short answers", [])

    out, _ = chat_with(
        FakeSessions(source, folder),
        "/memory",
        "/memory pytest",
        "/forget 1",
        "/forget 1",
        "/memory",
        memory=store,
        project=PROJECT,
    )

    assert f"{MARK}#1 project, 0 uses: tests run with pytest -q" in out
    assert f"{MARK}#2 global, 0 uses: short answers" in out
    assert f"{MARK}forgot #1 (project): tests run with pytest -q" in out
    assert f"{MARK}no such note" in out
    assert store.get(PROJECT, 1) is None
    assert store.get(PROJECT, 2) is not None


def test_a_command_is_not_a_message_to_the_agent(
    source: Path, folder: Path, store: MemoryStore
) -> None:
    sessions = FakeSessions(source, folder)

    chat_with(sessions, "/memory", "/forget 3", memory=store, project=PROJECT)

    assert sessions.opened[0].sent == []


def test_the_memory_steps_of_a_turn_are_lines_not_panels(
    source: Path, folder: Path
) -> None:
    steps = [
        Step("memory", "", {"ids": [3, 7]}),
        Step("tool_call", "remember", {"note": "run with make"}),
        Step("tool_result", "remember", {"id": 12, "text": "run with make"}),
    ]

    out, _ = chat_with(FakeSessions(source, folder, steps=steps), "hello")

    assert f"{MARK}using notes #3, #7 from earlier chats" in out
    assert f"{MARK}remembered #12 (project): run with make" in out
    assert "result" not in out
    assert "│" not in out.split("reply")[0]


def test_the_memory_steps_are_in_the_trace(source: Path, folder: Path) -> None:
    steps = [Step("memory", "", {"ids": [3]})]
    sessions = FakeSessions(source, folder, steps=steps)

    chat_with(sessions, "hello")

    trace = (folder.parent / "trace.jsonl").read_text(encoding="utf-8")
    assert '"kind": "memory"' in trace or '"kind":"memory"' in trace
    assert '"ids"' in trace
