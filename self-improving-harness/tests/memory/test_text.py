import pytest

from harness.memory.text import MAX_TERMS, search_terms, similarity, terms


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


def test_similarity_is_the_ratio_of_shared_terms_to_all_terms() -> None:
    # terms {alpha, bravo, charlie} and {alpha, bravo, delta}: 2 shared of 4.
    assert similarity("alpha bravo charlie", "alpha bravo delta") == 0.5


def test_a_note_without_terms_is_similar_to_nothing() -> None:
    assert similarity("", "") == 0
    assert similarity("a b", "alpha") == 0
