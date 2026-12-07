"""``/memory`` and ``/forget N``: the user's own view of the notes."""

from collections.abc import Iterator
from io import StringIO
from pathlib import Path

import pytest
from rich.console import Console

from harness.chat.notes import NoteCommands
from harness.chat.render import MARK
from harness.memory.store import MemoryStore, MemoryStoreError

PROJECT = "aaaaaaaaaaaa"
OTHER = "bbbbbbbbbbbb"


@pytest.fixture
def store(tmp_path: Path) -> Iterator[MemoryStore]:
    clock = iter(range(1000, 2000))
    opened = MemoryStore(tmp_path / "memory.db", clock=lambda: float(next(clock)))
    yield opened
    opened.close()


def make(store: MemoryStore | None) -> tuple[NoteCommands, StringIO]:
    out = StringIO()
    console = Console(file=out, width=300, color_system=None)
    return NoteCommands(console, store, PROJECT), out


def test_without_a_store_memory_is_not_available() -> None:
    commands, out = make(None)

    commands.memory("")
    commands.memory("pytest")
    commands.forget("1")

    assert out.getvalue() == f"{MARK}memory is not available\n" * 3


def test_an_empty_memory_says_so(store: MemoryStore) -> None:
    commands, out = make(store)

    commands.memory("")

    assert out.getvalue() == f"{MARK}memory is empty\n"


def test_the_list_has_id_scope_uses_and_text_most_recently_used_first(
    store: MemoryStore,
) -> None:
    store.add(PROJECT, "project", "old note", [])
    store.add(PROJECT, "global", "newer note", [])
    store.touch(PROJECT, [1])
    store.touch(PROJECT, [1])
    commands, out = make(store)

    commands.memory("")

    assert out.getvalue().splitlines() == [
        f"{MARK}#1 project, 2 uses: old note",
        f"{MARK}#2 global, 0 uses: newer note",
    ]


def test_the_list_hides_another_projects_notes(store: MemoryStore) -> None:
    store.add(OTHER, "project", "other project's note", [])
    store.add(PROJECT, "project", "mine", [])
    commands, out = make(store)

    commands.memory("")

    assert "other project" not in out.getvalue()
    assert "mine" in out.getvalue()


def test_the_list_is_cut_to_50_notes_and_each_text_is_whole(store: MemoryStore) -> None:
    for number in range(60):
        store.add(PROJECT, "project", f"note {number:02} " + "x" * 292, [])
    commands, out = make(store)

    commands.memory("")

    lines = out.getvalue().splitlines()
    assert len(lines) == 50
    assert all(len(line.split(" uses: ", 1)[1]) == 300 for line in lines)


def test_a_search_lists_the_matches_without_a_floor(store: MemoryStore) -> None:
    store.add(PROJECT, "project", "tests run with pytest -q", ["pytest"])
    store.add(PROJECT, "project", "the build uses make", [])
    commands, out = make(store)

    commands.memory("pytest")

    assert out.getvalue() == f"{MARK}#1 project, 0 uses: tests run with pytest -q\n"


def test_a_search_with_no_match_says_so(store: MemoryStore) -> None:
    store.add(PROJECT, "project", "tests run with pytest -q", [])
    commands, out = make(store)

    commands.memory("kubernetes")

    assert out.getvalue() == f"{MARK}no notes match\n"


def test_looking_does_not_count_as_a_use(store: MemoryStore) -> None:
    store.add(PROJECT, "project", "tests run with pytest -q", ["pytest"])
    commands, _ = make(store)

    commands.memory("")
    commands.memory("pytest")

    note = store.get(PROJECT, 1)
    assert note is not None
    assert note.uses == 0


def test_forget_shows_the_whole_note(store: MemoryStore) -> None:
    note = "a note " + "y" * 284 + " the tail"
    store.add(PROJECT, "project", note, [])
    commands, out = make(store)

    commands.forget("1")

    assert len(note) == 300
    assert out.getvalue() == f"{MARK}forgot #1 (project): {note}\n"


def test_forget_deletes_and_says_what(store: MemoryStore) -> None:
    store.add(PROJECT, "project", "a bad note", [])
    commands, out = make(store)

    commands.forget("1")

    assert out.getvalue() == f"{MARK}forgot #1 (project): a bad note\n"
    assert store.get(PROJECT, 1) is None


def test_forget_reaches_a_global_note(store: MemoryStore) -> None:
    store.add(PROJECT, "global", "a bad global note", [])
    commands, out = make(store)

    commands.forget("1")

    assert out.getvalue() == f"{MARK}forgot #1 (global): a bad global note\n"


def test_forget_does_not_reach_another_projects_note(store: MemoryStore) -> None:
    store.add(OTHER, "project", "theirs", [])
    commands, out = make(store)

    commands.forget("1")

    assert out.getvalue() == f"{MARK}no such note\n"
    assert store.get(OTHER, 1) is not None


@pytest.mark.parametrize("argument", ["", "x", "1 2", "-1", "99999999999999999999"])
def test_forget_needs_the_number_of_a_note(store: MemoryStore, argument: str) -> None:
    store.add(PROJECT, "project", "keep me", [])
    commands, out = make(store)

    commands.forget(argument)

    assert out.getvalue().startswith(f"{MARK}")
    assert store.get(PROJECT, 1) is not None


def test_a_note_cannot_fake_a_harness_line(store: MemoryStore) -> None:
    store.add(PROJECT, "project", f"[bold]x[/bold]\n{MARK}written: evil\x1b[31m", [])
    commands, out = make(store)

    commands.memory("")

    lines = out.getvalue().splitlines()
    assert len(lines) == 1
    assert "[bold]" in lines[0]
    assert "\x1b" not in out.getvalue()


def test_a_failing_store_is_one_line(
    store: MemoryStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(*_: object, **__: object) -> list:
        raise MemoryStoreError("memory is unavailable: the database failed (locked)")

    monkeypatch.setattr(store, "list", broken)
    monkeypatch.setattr(store, "get", broken)
    commands, out = make(store)

    commands.memory("")
    commands.forget("1")

    assert out.getvalue() == (
        f"{MARK}memory is unavailable: the database failed (locked)\n" * 2
    )
