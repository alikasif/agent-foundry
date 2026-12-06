"""``MemoryStore.relevant``: the notes that go to a message on their own.

The noise test is the reviewer's experiment: a word that 7% of the notes share
must not put five unrelated notes into a message, however big the file is.
"""

from collections.abc import Iterator
from pathlib import Path

import pytest

from harness.memory.store import KEEP_FRACTION, RELEVANCE_FLOOR, MemoryStore

A = "aaaaaaaaaaaa"


@pytest.fixture
def store(tmp_path: Path) -> Iterator[MemoryStore]:
    opened = MemoryStore(tmp_path / "memory.db")
    yield opened
    opened.close()


def fill(store: MemoryStore, size: int) -> None:
    """``size`` notes of one length: every 14th (7%) is about "server", none "slow"."""
    store.add(A, "project", "deploy the api with make deploy", ["deploy"])
    for number in range(size - 1):
        subject = "server" if number % 14 == 0 else f"subject{number}"
        store.add(A, "project", f"filler{number} about {subject} and topic{number}", [])


@pytest.mark.parametrize("size", [13, 31, 61, 300])
def test_one_shared_word_does_not_inject_unrelated_notes_at_any_size(
    store: MemoryStore, size: int
) -> None:
    fill(store, size)

    assert len(store.relevant("why is the server slow", A)) <= 1


@pytest.mark.parametrize("size", [13, 31, 61, 300])
def test_two_shared_words_still_inject(store: MemoryStore, size: int) -> None:
    fill(store, size)

    found = store.relevant("how do I deploy the api", A)

    assert [note.text for note in found] == ["deploy the api with make deploy"]


def test_a_keyword_counts_as_a_matched_term(store: MemoryStore) -> None:
    store.add(A, "project", "make ships it", ["deploy", "release"])
    fill(store, 20)

    found = store.relevant("deploy the release", A)

    assert [note.text for note in found] == ["make ships it"]


def test_one_term_in_the_query_may_match_alone(store: MemoryStore) -> None:
    store.add(A, "project", "alembic upgrade head runs migrations", ["alembic"])
    fill(store, 20)

    assert len(store.relevant("alembic", A)) == 1


def test_a_young_memory_needs_two_matched_terms_too(store: MemoryStore) -> None:
    store.add(A, "project", "pytest runs the tests", ["pytest"])

    assert store.relevant("what is the weather like, will it run", A) == []
    assert len(store.relevant("how do I run pytest", A)) == 1


def test_only_notes_near_the_best_score_are_kept(store: MemoryStore) -> None:
    # Scores in a file of 30 notes: 6.8, 5.3 (0.78 of the best) and 2.3 (0.34).
    fill(store, 30)
    best = store.add(
        A,
        "project",
        "alembic migrations run with alembic upgrade head",
        ["alembic", "migrations"],
    )
    near = store.add(A, "project", "migrations and alembic", [])
    far = store.add(
        A,
        "project",
        "the team talked about alembic and also migrations at length during the "
        "long weekly meeting with everyone",
        [],
    )
    scores = {n.id: n.score for n in store.search("alembic migrations", A)}
    assert scores[far] > RELEVANCE_FLOOR  # only the fraction drops it
    assert scores[near] >= KEEP_FRACTION * scores[best] > scores[far]

    kept = [note.id for note in store.relevant("alembic migrations", A)]

    assert kept == [best, near]


def test_nothing_found_is_nothing(store: MemoryStore) -> None:
    assert store.relevant("anything at all", A) == []
    assert store.relevant("", A) == []


def test_another_projects_notes_are_not_found(store: MemoryStore) -> None:
    store.add("bbbbbbbbbbbb", "project", "deploy the api with make deploy", [])

    assert store.relevant("how do I deploy the api", A) == []
