"""The relevance floor, checked against messages one would really send.

Print the scores with ``pytest -s tests/memory/test_calibration.py``; they are the
numbers in the comment above ``RELEVANCE_FLOOR`` in ``harness.memory.store``.
"""

from collections.abc import Iterator
from pathlib import Path

import pytest

from harness.memory.store import FLOOR_FROM_NOTES, RELEVANCE_FLOOR, MemoryStore

A, B = "aaaaaaaaaaaa", "bbbbbbbbbbbb"
# (project, scope, text, keywords): 18 notes, 4 of this chat's project, 4 of another
# and 10 global ones, as an agent might write them.
NOTES = [
    (A, "project", "tests run with `uv run pytest -q -m 'not live'`; the suite takes a minute", ["pytest", "tests"]),
    (A, "project", "database migrations are made with alembic revision --autogenerate and applied with alembic upgrade head", ["alembic", "migrations", "database"]),
    (A, "project", "lint with `uv run ruff check .` and format with `uv run ruff format .` before every commit", ["ruff", "lint", "format"]),
    (A, "project", "the API server starts with `uv run uvicorn app.main:app --reload` on port 8000", ["uvicorn", "server", "api"]),
    (B, "project", "this repo uses npm workspaces; build with npm run build in the root", ["npm", "build"]),
    (B, "project", "the frontend tests need a running Postgres; start it with docker compose up db", ["postgres", "docker", "frontend"]),
    (B, "project", "never edit generated files in src/gen; run make codegen instead", ["codegen", "generated"]),
    (B, "project", "releases are tagged vX.Y.Z and published by the GitHub Actions release workflow", ["release", "tag"]),
    (A, "global", "the user prefers short answers in bullet points, no emojis", ["style", "answers"]),
    (A, "global", "commit messages use the conventional commits format: feat, fix, docs, chore", ["git", "commit"]),
    (A, "global", "on Windows use forward slashes in bash commands and Python pathlib for paths", ["windows", "paths"]),
    (A, "global", "the user's timezone is Pacific; show times in 24 hour format", ["time", "timezone"]),
    (A, "global", "ask before deleting files; the user keeps notes in the docs folder", ["delete", "docs"]),
    (A, "global", "when a test is flaky, rerun it three times before reporting a failure", ["flaky", "tests"]),
    (A, "global", "python projects use uv, not pip; add dependencies with uv add", ["uv", "python", "dependencies"]),
    (A, "global", "secrets live in .env files that must never be read or printed", ["secrets", "env"]),
    (A, "global", "prefer small functions and early returns over nested conditions", ["style", "code"]),
    (A, "global", "docker images are built from the image folder; the build takes five minutes", ["docker", "image"]),
]  # fmt: skip
# A note of the corpus is about the task.
RELEVANT = [
    "run the tests and tell me what fails",
    "add a new column to the users table and create the migration",
    "why does the lint check fail on import order",
    "start the dev server so I can try the endpoint",
    "this test fails sometimes, can you look into it",
    "commit what we have with a proper message",
    "add the requests library to the project",
    "can you format the code before I commit",
    "how do I run the alembic migrations here",
    "the server on port 8000 does not answer",
    "write the release notes and tag the version",
    "install the pytest plugin with uv",
]
# No note is about it, and no word is shared.
UNRELATED = [
    "write a haiku about the moon",
    "what is the capital of Australia",
    "explain how a binary search tree works",
    "translate this sentence into French: good morning",
    "how many days until Christmas",
    "give me a recipe for banana bread",
    "draft an email to my landlord about the heating",
    "what is a good name for my cat",
]
# No note is about it, but a common word of some notes ("run", "user") is shared.
WEAK = [
    "please run through this idea with me: a game about gardening",
    "run the numbers on my household budget",
    "how should I run a team meeting",
    "who is the user of a poem like this",
    "what makes a good user story",
]


@pytest.fixture(scope="module")
def store(tmp_path_factory: pytest.TempPathFactory) -> Iterator[MemoryStore]:
    opened = MemoryStore(tmp_path_factory.mktemp("calibration") / "memory.db")
    for project, scope, text, keywords in NOTES:
        opened.add(project, scope, text, keywords)
    yield opened
    opened.close()


def best(store: MemoryStore, message: str) -> float:
    found = store.search(message, A, limit=5)
    return found[0].score if found else 0.0


def test_the_scores_of_the_pairs(store: MemoryStore) -> None:
    scores = {
        name: [best(store, message) for message in group]
        for name, group in (
            ("relevant", RELEVANT),
            ("unrelated", UNRELATED),
            ("weak", WEAK),
        )
    }
    for name, values in scores.items():
        print(f"{name}: {min(values):.2f} to {max(values):.2f}")

    assert min(scores["relevant"]) > RELEVANCE_FLOOR
    assert max(scores["weak"]) < RELEVANCE_FLOOR
    assert max(scores["unrelated"]) == 0


@pytest.mark.parametrize("message", RELEVANT)
def test_a_relevant_message_gets_a_note_at_the_floor(
    store: MemoryStore, message: str
) -> None:
    assert store.search(message, A, limit=5, floor=RELEVANCE_FLOOR)


@pytest.mark.parametrize("message", UNRELATED + WEAK)
def test_an_irrelevant_message_gets_no_note_at_the_floor(
    store: MemoryStore, message: str
) -> None:
    assert store.search(message, A, limit=5, floor=RELEVANCE_FLOOR) == []


def test_another_projects_notes_are_not_a_match(store: MemoryStore) -> None:
    assert store.search("npm build the workspaces", A, floor=RELEVANCE_FLOOR) == []
    assert store.search("npm build the workspaces", B, floor=RELEVANCE_FLOOR)


def scores_with(path: Path, size: int, messages: list[str]) -> list[float]:
    """The best score of each message, with the first ``size`` notes only."""
    opened = MemoryStore(path)
    try:
        for project, scope, text, keywords in NOTES[:size]:
            opened.add(project, scope, text, keywords)
        return [best(opened, message) for message in messages]
    finally:
        opened.close()


def test_a_memory_of_one_or_two_notes_scores_about_zero(tmp_path: Path) -> None:
    for size in (1, 2):
        score = scores_with(tmp_path / f"{size}.db", size, ["run the pytest tests"])[0]

        assert 0 < score < 0.001


def test_the_floor_works_from_the_notes_it_is_applied_at(tmp_path: Path) -> None:
    # The first notes are about tests, migrations, lint, the server and commits.
    about_a_note = [RELEVANT[0], RELEVANT[1], RELEVANT[2], RELEVANT[3], RELEVANT[5]]
    relevant = scores_with(tmp_path / "relevant.db", FLOOR_FROM_NOTES, about_a_note)
    weak = scores_with(tmp_path / "weak.db", FLOOR_FROM_NOTES, WEAK)
    print(
        f"{FLOOR_FROM_NOTES} notes: relevant {min(relevant):.2f}, weak {max(weak):.2f}"
    )

    assert min(relevant) > RELEVANCE_FLOOR > max(weak)


# With the notes above, `relevant` also needs 2 matched query terms. These relevant
# messages share only one term with their note (and a keyword is one term), so no
# note goes to them on its own; the agent has `recall`. Written down, not hidden.
ONE_TERM = [
    "add a new column to the users table and create the migration",
    "this test fails sometimes, can you look into it",
    "write the release notes and tag the version",
    "install the pytest plugin with uv",
]


def test_relevant_gives_a_note_to_a_message_that_shares_two_terms(
    store: MemoryStore,
) -> None:
    for message in set(RELEVANT) - set(ONE_TERM):
        assert store.relevant(message, A), message


@pytest.mark.parametrize("message", ONE_TERM)
def test_relevant_gives_nothing_for_one_shared_term(
    store: MemoryStore, message: str
) -> None:
    assert store.relevant(message, A) == []
    assert store.search(message, A, floor=RELEVANCE_FLOOR)  # the floor alone passes it


@pytest.mark.parametrize("message", UNRELATED + WEAK)
def test_relevant_gives_nothing_for_an_irrelevant_message(
    store: MemoryStore, message: str
) -> None:
    assert store.relevant(message, A) == []
