import sqlite3
from collections.abc import Iterator
from pathlib import Path

import pytest

from harness.memory.store import (
    FLOOR_FROM_NOTES,
    RELEVANCE_FLOOR,
    MemoryStore,
    MemoryStoreError,
)

A, B = "aaaaaaaaaaaa", "bbbbbbbbbbbb"


class Clock:
    """Time that moves only when told to, so that orders are certain."""

    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


@pytest.fixture
def clock() -> Clock:
    return Clock()


@pytest.fixture
def store(tmp_path: Path, clock: Clock) -> Iterator[MemoryStore]:
    opened = MemoryStore(tmp_path / "memory.db", clock=clock)
    yield opened
    opened.close()


def test_a_new_database_is_made_with_its_folder_and_schema_version(
    tmp_path: Path,
) -> None:
    path = tmp_path / "new folder" / "memory.db"

    MemoryStore(path).close()

    with sqlite3.connect(path) as connection:
        assert connection.execute("PRAGMA user_version").fetchone() == (1,)
        assert connection.execute("PRAGMA journal_mode").fetchone() == ("wal",)
    connection.close()


def test_a_note_is_added_and_read_back(store: MemoryStore) -> None:
    note_id = store.add(A, "project", "tests run with pytest -q", ["pytest", "tests"])

    note = store.get(A, note_id)

    assert note is not None
    assert (note.id, note.scope, note.text) == (
        note_id,
        "project",
        "tests run with pytest -q",
    )
    assert note.keywords == ["pytest", "tests"]
    assert (note.uses, note.created, note.last_used) == (0, 1000.0, 1000.0)


def test_ids_differ(store: MemoryStore) -> None:
    assert store.add(A, "project", "one note", []) != store.add(A, "project", "two", [])


def test_a_missing_note_is_none(store: MemoryStore) -> None:
    assert store.get(A, 99) is None


def test_update_changes_the_text_and_keeps_the_keywords_unless_given(
    store: MemoryStore,
) -> None:
    note_id = store.add(A, "project", "old text", ["keep"])

    assert store.update(A, note_id, "new text", None) is True
    note = store.get(A, note_id)
    assert note is not None
    assert (note.text, note.keywords) == ("new text", ["keep"])

    assert store.update(A, note_id, "newer text", ["fresh", "ones"]) is True
    note = store.get(A, note_id)
    assert note is not None
    assert note.keywords == ["fresh", "ones"]


def test_update_of_a_missing_note_is_false(store: MemoryStore) -> None:
    assert store.update(A, 5, "text", None) is False


def test_delete_removes_the_note(store: MemoryStore) -> None:
    note_id = store.add(A, "project", "short lived", [])

    assert store.delete(A, note_id) is True
    assert store.get(A, note_id) is None
    assert store.delete(A, note_id) is False


def test_search_finds_a_stemmed_word(store: MemoryStore) -> None:
    store.add(A, "project", "migrations are run with alembic upgrade head", [])

    found = store.search("how do I run a migration", A)

    assert [note.text for note in found] == [
        "migrations are run with alembic upgrade head"
    ]


def test_search_finds_through_the_keywords_and_ranks_them_higher(
    store: MemoryStore,
) -> None:
    in_text = store.add(A, "project", "the flaky suite needs a retry", [])
    in_keywords = store.add(A, "project", "retry twice, then report it", ["flaky"])

    found = store.search("flaky", A)

    assert [note.id for note in found] == [in_keywords, in_text]
    assert found[0].score > found[1].score > 0


def test_search_is_limited(store: MemoryStore) -> None:
    for number in range(8):
        store.add(A, "project", f"pytest note number {number}", [])

    assert len(store.search("pytest", A, limit=3)) == 3


def fill(store: MemoryStore, count: int) -> None:
    """Notes that match nothing the tests search for."""
    for number in range(count):
        store.add(B, "project", f"filler{number} about subject{number}", [])


def test_search_floor_drops_weak_matches(store: MemoryStore) -> None:
    store.add(A, "project", "pytest runs the tests", [])
    fill(store, FLOOR_FROM_NOTES)
    best = store.search("pytest", A)[0].score

    assert store.search("pytest", A, floor=best + 1) == []
    assert len(store.search("pytest", A, floor=best)) == 1


@pytest.mark.parametrize("size", [1, 2, 3, 5, FLOOR_FROM_NOTES - 1])
def test_a_young_memory_has_no_floor(store: MemoryStore, size: int) -> None:
    store.add(A, "project", "pytest runs the tests", ["pytest"])
    fill(store, size - 1)

    found = store.search("how do I run pytest", A, floor=RELEVANCE_FLOOR)

    assert [note.text for note in found] == ["pytest runs the tests"]


def test_the_floor_applies_from_the_twelfth_note_of_the_file(
    store: MemoryStore,
) -> None:
    store.add(A, "project", "pytest runs the tests", [])
    fill(store, FLOOR_FROM_NOTES - 2)
    assert store.search("pytest", A, floor=100)

    fill(store, 1)

    assert store.search("pytest", A, floor=100) == []


def test_search_ties_go_to_the_note_used_most_recently(
    store: MemoryStore, clock: Clock
) -> None:
    first = store.add(A, "project", "uses pytest here", [])
    second = store.add(A, "project", "uses pytest here", [])
    clock.now += 10
    store.touch(A, [first])

    assert [note.id for note in store.search("pytest", A)] == [first, second]


@pytest.mark.parametrize(
    "text", ["", "   ", '"', "AND OR NOT", "a:b * ^ (", "\x00", "-", "NEAR(a b)"]
)
def test_odd_search_text_finds_nothing_and_does_not_raise(
    store: MemoryStore, text: str
) -> None:
    store.add(A, "project", "something to find", [])

    assert store.search(text, A) == []


def test_search_with_operators_inside_real_words_still_finds(
    store: MemoryStore,
) -> None:
    store.add(A, "project", "never commit the lockfile near releases", [])

    assert len(store.search('lockfile AND "NOT', A)) == 1


def test_updated_text_is_searched_and_the_old_text_is_not(store: MemoryStore) -> None:
    note_id = store.add(A, "project", "uses mercurial", [])
    store.update(A, note_id, "uses subversion", None)

    assert store.search("mercurial", A) == []
    assert [note.id for note in store.search("subversion", A)] == [note_id]


def test_a_deleted_note_is_not_found(store: MemoryStore) -> None:
    note_id = store.add(A, "project", "uses mercurial", [])
    store.delete(A, note_id)

    assert store.search("mercurial", A) == []


def test_touch_counts_uses_and_sets_the_time(store: MemoryStore, clock: Clock) -> None:
    note_id = store.add(A, "project", "a note", [])
    clock.now = 2000.0

    store.touch(A, [note_id])
    store.touch(A, [note_id, 12345])

    note = store.get(A, note_id)
    assert note is not None
    assert (note.uses, note.last_used, note.created) == (2, 2000.0, 1000.0)


def test_touch_of_nothing_is_fine(store: MemoryStore) -> None:
    store.touch(A, [])


def test_touch_does_not_change_what_is_searched(store: MemoryStore) -> None:
    note_id = store.add(A, "project", "uses pytest here", [])
    store.touch(A, [note_id])

    assert [note.id for note in store.search("pytest", A)] == [note_id]


def test_list_puts_the_most_recently_used_first(
    store: MemoryStore, clock: Clock
) -> None:
    old = store.add(A, "project", "old", [])
    clock.now += 1
    new = store.add(A, "project", "new", [])
    clock.now += 1
    store.touch(A, [old])

    assert [note.id for note in store.list(A, limit=50)] == [old, new]
    assert [note.id for note in store.list(A, limit=1)] == [old]


def test_count_is_by_scope(store: MemoryStore) -> None:
    store.add(A, "project", "one", [])
    store.add(A, "project", "two", [])
    store.add(A, "global", "three", [])
    store.add(B, "project", "other", [])

    assert store.count(A, "project") == 2
    assert store.count(A, "global") == 1
    assert store.count(B, "project") == 1


def test_a_project_sees_its_own_notes_and_the_global_ones(store: MemoryStore) -> None:
    own = store.add(A, "project", "pytest here", [])
    everywhere = store.add(A, "global", "pytest always", [])

    assert {note.id for note in store.search("pytest", A)} == {own, everywhere}
    assert {note.id for note in store.search("pytest", B)} == {everywhere}
    scopes = {note.id: note.scope for note in store.search("pytest", A)}
    assert scopes == {own: "project", everywhere: "global"}


def test_another_projects_note_is_nowhere_to_be_seen(store: MemoryStore) -> None:
    secret = store.add(B, "project", "pytest in the other project", [])

    assert store.get(A, secret) is None
    assert store.search("pytest", A) == []
    assert store.list(A, limit=50) == []
    assert store.update(A, secret, "overwritten", None) is False
    assert store.delete(A, secret) is False
    store.touch(A, [secret])
    note = store.get(B, secret)
    assert note is not None
    assert (note.text, note.uses) == ("pytest in the other project", 0)


def test_search_and_list_can_be_narrowed_to_a_scope(store: MemoryStore) -> None:
    own = store.add(A, "project", "pytest here", [])
    everywhere = store.add(A, "global", "pytest always", [])

    assert [n.id for n in store.search("pytest", A, scope="project")] == [own]
    assert [n.id for n in store.search("pytest", A, scope="global")] == [everywhere]
    assert [n.id for n in store.list(A, limit=50, scope="global")] == [everywhere]


def test_a_global_note_may_be_changed_from_any_project(store: MemoryStore) -> None:
    note_id = store.add(A, "global", "shared", [])

    assert store.update(B, note_id, "shared and changed", None) is True
    assert store.delete(B, note_id) is True


def test_a_second_store_on_the_file_sees_what_the_first_wrote(
    tmp_path: Path, store: MemoryStore
) -> None:
    other = MemoryStore(tmp_path / "memory.db")
    try:
        note_id = store.add(A, "project", "written by the first chat", [])

        assert [n.id for n in other.search("chat", A)] == [note_id]
    finally:
        other.close()


def test_a_database_of_another_version_is_reported_and_left_alone(
    tmp_path: Path,
) -> None:
    path = tmp_path / "memory.db"
    with sqlite3.connect(path) as connection:
        connection.execute("CREATE TABLE notes (x)")
        connection.execute("PRAGMA user_version = 7")
    connection.close()
    before = path.read_bytes()

    with pytest.raises(MemoryStoreError, match="version"):
        MemoryStore(path)

    assert path.read_bytes() == before
    assert not (tmp_path / "memory.db-wal").exists()


def test_a_database_that_is_not_ours_is_reported_and_left_alone(
    tmp_path: Path,
) -> None:
    path = tmp_path / "other.db"
    with sqlite3.connect(path) as connection:
        connection.execute("CREATE TABLE something (x)")
    connection.close()
    before = path.read_bytes()

    with pytest.raises(MemoryStoreError):
        MemoryStore(path)

    assert path.read_bytes() == before


def test_a_file_that_is_no_database_is_reported(tmp_path: Path) -> None:
    path = tmp_path / "memory.db"
    path.write_bytes(b"this is not a database at all" * 100)

    with pytest.raises(MemoryStoreError, match="memory"):
        MemoryStore(path)


def test_a_path_that_cannot_be_opened_is_reported(tmp_path: Path) -> None:
    (tmp_path / "memory.db").mkdir()

    with pytest.raises(MemoryStoreError):
        MemoryStore(tmp_path / "memory.db")


def test_a_folder_that_cannot_be_made_is_reported(tmp_path: Path) -> None:
    (tmp_path / "file").write_text("x")

    with pytest.raises(MemoryStoreError):
        MemoryStore(tmp_path / "file" / "memory.db")


def test_the_error_names_no_sql(tmp_path: Path) -> None:
    path = tmp_path / "memory.db"
    path.write_bytes(b"junk" * 1000)

    with pytest.raises(MemoryStoreError) as error:
        MemoryStore(path)

    assert "SELECT" not in str(error.value).upper()
    assert "PRAGMA" not in str(error.value).upper()


def test_a_database_that_fails_later_is_reported_not_raised_raw(
    tmp_path: Path,
) -> None:
    opened = MemoryStore(tmp_path / "memory.db")
    opened.close()

    with pytest.raises(MemoryStoreError):
        opened.search("pytest", A)
