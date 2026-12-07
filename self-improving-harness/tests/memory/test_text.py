import pytest

from harness.memory.text import MAX_TERMS, SIMILAR_AT, search_terms, similarity, terms


def test_terms_are_lower_case_words_of_three_characters_or_more() -> None:
    assert terms("Run Pytest -q on the DB") == ["run", "pytest"]


def test_stop_words_are_dropped() -> None:
    assert terms("how do you run the tests with this") == ["run", "tests"]


def test_a_word_is_kept_once_in_order() -> None:
    assert terms("sync run sync pytest run") == ["sync", "run", "pytest"]


def test_at_most_twelve_terms() -> None:
    words = " ".join(f"word{number}" for number in range(30))

    assert len(terms(words)) == MAX_TERMS == 12


def test_the_search_text_quotes_each_term_and_joins_with_or() -> None:
    assert search_terms("run pytest quietly") == '"run" OR "pytest" OR "quietly"'


@pytest.mark.parametrize(
    "text",
    [
        "",
        "   ",
        "a an of",
        '"',
        '"unbalanced quote',
        "AND OR NOT NEAR",
        "col:value * ^ ( ) -",
        "path/to/file.py::test_x[1]",
        "\x00\x01",
        "naive café 日本語",
    ],
)
def test_search_text_is_a_string_for_any_text(text: str) -> None:
    result = search_terms(text)

    assert isinstance(result, str)
    assert '""' not in result


@pytest.mark.parametrize("junk", [None, 5, 3.5, [], {"a": 1}, b"bytes"])
def test_search_text_does_not_raise_for_what_is_no_text(junk: object) -> None:
    assert search_terms(junk) == ""
    assert terms(junk) == []


def test_fts_operators_become_plain_quoted_words() -> None:
    assert search_terms("tests NEAR migrations") == '"tests" OR "near" OR "migrations"'


def test_identical_notes_are_fully_similar() -> None:
    assert similarity("Tests run with pytest -q", "tests run with pytest -q") == 1.0


def test_unrelated_notes_are_not_similar() -> None:
    assert (
        similarity("tests run with pytest", "deploy goes through the staging box") == 0
    )


def test_similarity_is_the_ratio_of_shared_words_to_all_words_in_long_notes() -> None:
    first = "the billing service deploys with make deploy after the tests pass on main"
    second = first + " today"

    assert similarity(first, second) == pytest.approx(12 / 13)


@pytest.mark.parametrize(
    ("first", "second"),
    [
        ("Use ruff", "Do not use ruff"),
        ("Use ruff for lint", "Do not use ruff for lint"),
        ("Python version is 3.12", "Python version is 3.11"),
        ("Frontend tests: npm test", "Backend tests: npm test"),
        ("Run lint after tests", "Run lint before tests"),
        (
            "Deploy with make deploy-prod after tests",
            "Never deploy with make deploy-prod before tests",
        ),
        (
            "The billing service runs on Python 3.12 with uv and ruff in CI jobs",
            "The billing service runs on Python 3.11 with uv and ruff in CI jobs",
        ),
        (
            "Always run the full test suite with pytest before pushing a branch",
            "Never run the full test suite with pytest before pushing a branch",
        ),
        (
            "Do not commit the lockfile when the dependencies did not change at all",
            "Commit the lockfile when the dependencies did not change at all",
        ),
    ],
)
def test_notes_that_say_something_different_are_not_duplicates(
    first: str, second: str
) -> None:
    assert similarity(first, second) < SIMILAR_AT
    assert similarity(second, first) < SIMILAR_AT


@pytest.mark.parametrize(
    ("first", "second"),
    [
        (
            "Tests run with pytest -q after uv sync",
            "tests run with pytest -q after a uv sync",
        ),
        ("Run the tests with pytest -q.", "run the tests with pytest -q"),
        (
            "The API server starts with uvicorn app.main:app on port 8000",
            "The API server starts with uvicorn app.main:app on port 8000 locally",
        ),
    ],
)
def test_notes_that_say_the_same_are_duplicates(first: str, second: str) -> None:
    assert similarity(first, second) >= SIMILAR_AT


def test_a_note_without_terms_is_similar_to_nothing() -> None:
    assert similarity("", "") == 0
    assert similarity("!!", "??") == 0
