import asyncio
import inspect
import threading
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from harness.memory.store import MemoryStore
from harness.tools.memory.tool import MAX_NOTES, make_memory_tools

A, B = "aaaaaaaaaaaa", "bbbbbbbbbbbb"
KEY = "sk-or-test-0123456789"


def redact(text: str) -> str:
    return text.replace(KEY, "[redacted]")


@pytest.fixture
def store(tmp_path: Path) -> Iterator[MemoryStore]:
    opened = MemoryStore(tmp_path / "memory.db")
    yield opened
    opened.close()


def call(store: MemoryStore, name: str, project: str = A, **arguments: Any) -> dict:
    tools = make_memory_tools(store, project, redact)
    return asyncio.run(tools[name](**arguments))


def test_the_four_tools_have_the_names_and_arguments_the_model_sees(
    store: MemoryStore,
) -> None:
    tools = make_memory_tools(store, A, redact)

    assert list(tools) == ["remember", "recall", "update", "forget"]
    assert [tool.__name__ for tool in tools.values()] == list(tools)
    parameters = {
        name: list(inspect.signature(tool).parameters) for name, tool in tools.items()
    }
    assert parameters == {
        "remember": ["note", "keywords", "scope"],
        "recall": ["query", "scope", "limit"],
        "update": ["id", "note", "keywords"],
        "forget": ["id"],
    }


# remember


def test_remember_saves_a_note_in_the_project_by_default(store: MemoryStore) -> None:
    result = call(store, "remember", note="tests run with pytest -q")

    assert set(result) == {"id", "text"}
    note = store.get(A, result["id"])
    assert note is not None
    assert (note.scope, note.text, note.keywords) == (
        "project",
        "tests run with pytest -q",
        [],
    )
    assert store.get(B, result["id"]) is None


def test_remember_keeps_keywords_and_a_global_scope(store: MemoryStore) -> None:
    result = call(
        store,
        "remember",
        note="the user wants short answers",
        keywords=["style", "answers"],
        scope="global",
    )

    note = store.get(B, result["id"])
    assert note is not None
    assert (note.scope, note.keywords) == ("global", ["style", "answers"])


def test_remember_makes_a_note_one_line_without_extra_spaces(
    store: MemoryStore,
) -> None:
    result = call(
        store, "remember", note="  run   tests\n\nwith pytest  ", keywords=[" a  b "]
    )

    note = store.get(A, result["id"])
    assert note is not None
    assert (note.text, note.keywords) == ("run tests with pytest", ["a b"])


def test_remember_redacts_secrets_in_the_note_and_the_keywords(
    store: MemoryStore,
) -> None:
    result = call(
        store, "remember", note=f"the key is {KEY} for the api", keywords=[KEY, "api"]
    )

    note = store.get(A, result["id"])
    assert note is not None
    assert KEY not in note.text
    assert "[redacted]" in note.text
    assert note.keywords == ["[redacted]", "api"]


@pytest.mark.parametrize("note", [None, 5, 3.5, [], {"a": "b"}, True, "", "  \n "])
def test_remember_refuses_what_is_no_note(store: MemoryStore, note: object) -> None:
    result = call(store, "remember", note=note)

    assert list(result) == ["error"]
    assert "note" in result["error"]
    assert store.count(A, "project") == 0


def test_remember_refuses_a_long_note_and_says_to_shorten_it(
    store: MemoryStore,
) -> None:
    assert "id" in call(store, "remember", note="x" * 300)

    result = call(store, "remember", note="x" * 301)

    assert "shorten" in result["error"]
    assert "300" in result["error"]
    assert store.count(A, "project") == 1


@pytest.mark.parametrize(
    "keywords",
    [
        "pytest",
        5,
        {"a": 1},
        [5],
        [None],
        [""],
        ["  "],
        ["x" * 31],
        [str(n) for n in range(9)],
    ],
)
def test_remember_refuses_bad_keywords(store: MemoryStore, keywords: object) -> None:
    result = call(store, "remember", note="a fine note", keywords=keywords)

    assert "keywords" in result["error"]
    assert store.count(A, "project") == 0


def test_remember_takes_eight_keywords_of_thirty_characters(
    store: MemoryStore,
) -> None:
    keywords = ["k" * 30] * 7 + ["last"]

    assert "id" in call(store, "remember", note="a fine note", keywords=keywords)


@pytest.mark.parametrize("scope", ["all", "everywhere", "", None, 3, ["project"]])
def test_remember_refuses_another_scope(store: MemoryStore, scope: object) -> None:
    result = call(store, "remember", note="a fine note", scope=scope)

    assert "scope" in result["error"]
    assert "project" in result["error"] and "global" in result["error"]


def test_remember_does_not_save_a_very_similar_note_and_names_it(
    store: MemoryStore,
) -> None:
    first = call(store, "remember", note="tests run with pytest -q after uv sync")

    result = call(store, "remember", note="Tests run with pytest -q after a uv sync")

    assert result["similar"] == {
        "id": first["id"],
        "scope": "project",
        "text": "tests run with pytest -q after uv sync",
    }
    assert "update" in result["note"]
    assert "id" not in result
    assert store.count(A, "project") == 1


def test_remember_saves_a_note_that_is_only_somewhat_alike(store: MemoryStore) -> None:
    call(store, "remember", note="tests run with pytest -q after uv sync")

    result = call(store, "remember", note="lint runs with ruff check after uv sync")

    assert "id" in result


def test_a_global_note_does_not_block_a_project_note(store: MemoryStore) -> None:
    call(store, "remember", note="Run the tests with pytest -q", scope="global")

    result = call(
        store, "remember", note="Run the tests with pytest -q", scope="project"
    )

    assert "id" in result
    assert store.count(A, "project") == 1


def test_a_project_note_does_not_block_a_global_note(store: MemoryStore) -> None:
    call(store, "remember", note="Run the tests with pytest -q", scope="project")

    result = call(
        store, "remember", note="Run the tests with pytest -q", scope="global"
    )

    assert "id" in result
    assert store.count(A, "global") == 1


def test_a_duplicate_in_the_target_scope_names_that_scope(store: MemoryStore) -> None:
    call(store, "remember", note="Run the tests with pytest -q", scope="project")
    first = call(store, "remember", note="Run the tests with pytest -q", scope="global")

    project = call(
        store, "remember", note="run the tests with pytest -q", scope="project"
    )
    everywhere = call(
        store, "remember", note="run the tests with pytest -q", scope="global"
    )

    assert project["similar"]["scope"] == "project"
    assert everywhere["similar"] == {
        "id": first["id"],
        "scope": "global",
        "text": "Run the tests with pytest -q",
    }


@pytest.mark.parametrize(
    ("first", "second"),
    [
        ("Use ruff", "Do not use ruff"),
        ("Python version is 3.12", "Python version is 3.11"),
        ("Frontend tests: npm test", "Backend tests: npm test"),
        ("Run lint after tests", "Run lint before tests"),
    ],
)
def test_notes_that_say_something_different_are_both_saved(
    store: MemoryStore, first: str, second: str
) -> None:
    assert "id" in call(store, "remember", note=first)

    assert "id" in call(store, "remember", note=second)
    assert store.count(A, "project") == 2


def test_a_note_of_another_project_is_no_duplicate(store: MemoryStore) -> None:
    call(store, "remember", project=B, note="tests run with pytest -q after uv sync")

    result = call(store, "remember", note="tests run with pytest -q after uv sync")

    assert "id" in result


def test_remember_stops_at_the_cap_of_a_scope(store: MemoryStore) -> None:
    for number in range(MAX_NOTES):
        store.add(A, "project", f"note{number} about thing{number}", [])

    full = call(store, "remember", note="one more distinct fact about zebras")

    assert MAX_NOTES == 500
    assert "update" in full["error"] and "forget" in full["error"]
    assert store.count(A, "project") == 500
    # Another scope and another project have room.
    assert "id" in call(store, "remember", note="a global fact", scope="global")
    assert "id" in call(store, "remember", project=B, note="another project's fact")


# recall


def test_recall_finds_notes_and_shows_id_scope_text_and_keywords(
    store: MemoryStore,
) -> None:
    mine = store.add(A, "project", "migrations run with alembic", ["alembic"])
    everywhere = store.add(A, "global", "alembic is the migration tool", [])

    result = call(store, "recall", query="how are migrations run")

    assert set(result) == {"notes"}
    assert {note["id"] for note in result["notes"]} == {mine, everywhere}
    shown = next(note for note in result["notes"] if note["id"] == mine)
    assert shown == {
        "id": mine,
        "scope": "project",
        "text": "migrations run with alembic",
        "keywords": ["alembic"],
    }


def test_recall_counts_a_use_of_what_it_returns(store: MemoryStore) -> None:
    found = store.add(A, "project", "migrations run with alembic", [])
    other = store.add(A, "project", "unrelated fact about zebras", [])

    call(store, "recall", query="migrations")

    note, untouched = store.get(A, found), store.get(A, other)
    assert note is not None and untouched is not None
    assert (note.uses, untouched.uses) == (1, 0)


def test_recall_with_no_match_is_an_empty_list(store: MemoryStore) -> None:
    store.add(A, "project", "migrations run with alembic", [])

    assert call(store, "recall", query="zebras") == {"notes": []}


def test_recall_never_shows_another_projects_note(store: MemoryStore) -> None:
    store.add(B, "project", "migrations run with alembic", [])

    assert call(store, "recall", query="migrations") == {"notes": []}


def test_recall_can_be_narrowed_to_a_scope(store: MemoryStore) -> None:
    store.add(A, "project", "alembic in the project", [])
    everywhere = store.add(A, "global", "alembic everywhere", [])

    result = call(store, "recall", query="alembic", scope="global")

    assert [note["id"] for note in result["notes"]] == [everywhere]


def test_recall_returns_at_most_the_limit(store: MemoryStore) -> None:
    for number in range(8):
        store.add(A, "project", f"alembic note number {number}", [])

    assert len(call(store, "recall", query="alembic")["notes"]) == 5
    assert len(call(store, "recall", query="alembic", limit=2)["notes"]) == 2
    assert len(call(store, "recall", query="alembic", limit=10)["notes"]) == 8


@pytest.mark.parametrize("query", [None, 5, [], "", "   "])
def test_recall_refuses_what_is_no_query(store: MemoryStore, query: object) -> None:
    assert "query" in call(store, "recall", query=query)["error"]


@pytest.mark.parametrize("scope", ["none", None, 1, ""])
def test_recall_refuses_another_scope(store: MemoryStore, scope: object) -> None:
    assert "scope" in call(store, "recall", query="alembic", scope=scope)["error"]


@pytest.mark.parametrize("limit", [0, -1, 11, 2.5, "3", None, True])
def test_recall_refuses_a_bad_limit(store: MemoryStore, limit: object) -> None:
    assert "limit" in call(store, "recall", query="alembic", limit=limit)["error"]


@pytest.mark.parametrize("query", ['"', "AND OR NOT", "a:b * ^ (", "\x00", "NEAR(a b)"])
def test_recall_takes_odd_text_without_error(store: MemoryStore, query: str) -> None:
    store.add(A, "project", "alembic", [])

    assert call(store, "recall", query=query) == {"notes": []}


# update


def test_update_changes_the_text_and_keeps_the_keywords(store: MemoryStore) -> None:
    found = store.add(A, "project", "old text", ["keep"])

    result = call(store, "update", id=found, note="new text")

    assert result == {"id": found, "updated": True, "text": "new text"}
    note = store.get(A, found)
    assert note is not None
    assert (note.text, note.keywords) == ("new text", ["keep"])


def test_update_can_replace_the_keywords_and_redacts(store: MemoryStore) -> None:
    found = store.add(A, "project", "old text", ["keep"])

    call(store, "update", id=found, note=f"new {KEY}", keywords=["fresh"])

    note = store.get(A, found)
    assert note is not None
    assert (note.text, note.keywords) == ("new [redacted]", ["fresh"])


def test_update_can_change_a_global_note_from_another_project(
    store: MemoryStore,
) -> None:
    found = store.add(A, "global", "old", [])

    assert call(store, "update", project=B, id=found, note="new")["updated"] is True


@pytest.mark.parametrize("found", [True, False])
def test_update_of_a_missing_or_foreign_note_is_not_found(
    store: MemoryStore, found: bool
) -> None:
    foreign = store.add(B, "project", "other project", [])

    result = call(store, "update", id=foreign if found else 999, note="changed")

    assert result == {"error": f"note {foreign if found else 999} not found"}
    note = store.get(B, foreign)
    assert note is not None
    assert note.text == "other project"


@pytest.mark.parametrize("id_", [None, "1", 1.5, True, 0, -3, [1]])
def test_update_refuses_a_bad_id(store: MemoryStore, id_: object) -> None:
    assert "id" in call(store, "update", id=id_, note="text")["error"]


def test_update_checks_the_note_and_the_keywords_like_remember(
    store: MemoryStore,
) -> None:
    found = store.add(A, "project", "old", [])

    assert "note" in call(store, "update", id=found, note="")["error"]
    assert "shorten" in call(store, "update", id=found, note="x" * 301)["error"]
    assert (
        "keywords" in call(store, "update", id=found, note="n", keywords="no")["error"]
    )
    note = store.get(A, found)
    assert note is not None
    assert note.text == "old"


# forget


def test_forget_removes_the_note(store: MemoryStore) -> None:
    found = store.add(A, "project", "short lived", [])

    assert call(store, "forget", id=found) == {"id": found, "forgotten": True}
    assert store.get(A, found) is None


def test_forget_of_a_missing_or_foreign_note_is_not_found(store: MemoryStore) -> None:
    foreign = store.add(B, "project", "other project", [])

    assert call(store, "forget", id=foreign) == {"error": f"note {foreign} not found"}
    assert call(store, "forget", id=999) == {"error": "note 999 not found"}
    assert store.get(B, foreign) is not None


@pytest.mark.parametrize("id_", [None, "1", 1.5, True, 0, -3, [1]])
def test_forget_refuses_a_bad_id(store: MemoryStore, id_: object) -> None:
    assert "id" in call(store, "forget", id=id_)["error"]


# the database fails


@pytest.mark.parametrize(
    ("name", "arguments"),
    [
        ("remember", {"note": "a note"}),
        ("recall", {"query": "a note"}),
        ("update", {"id": 1, "note": "a note"}),
        ("forget", {"id": 1}),
    ],
)
def test_a_failing_database_is_an_error_result_without_sql(
    tmp_path: Path, name: str, arguments: dict
) -> None:
    broken = MemoryStore(tmp_path / "memory.db")
    broken.close()

    result = call(broken, name, **arguments)

    assert list(result) == ["error"]
    assert "memory" in result["error"]
    assert not {"select", "insert", "update notes", "fts"} & set(
        result["error"].lower().split()
    )


def test_the_database_is_used_from_a_thread_so_that_the_loop_is_not_blocked(
    store: MemoryStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: list[int] = []
    real = store.search

    def spy(*args: Any, **kwargs: Any):
        seen.append(threading.get_ident())
        return real(*args, **kwargs)

    monkeypatch.setattr(store, "search", spy)

    call(store, "recall", query="alembic")

    assert seen
    assert threading.get_ident() not in seen
