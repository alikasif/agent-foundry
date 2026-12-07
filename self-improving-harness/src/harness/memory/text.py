"""Search terms from free text, and how alike two notes are."""

import re

MAX_TERMS = 12
MIN_CHARS = 3
# A note this alike (shared terms / all terms) to a new one is a duplicate of it.
SIMILAR_AT = 0.6

# Letters and digits of any language; "_" and punctuation separate words.
_WORD = re.compile(r"[^\W_]+")
# Words that say nothing about a topic. Shorter than MIN_CHARS ones are dropped anyway.
_STOP = frozenset(
    """
    the and for are but not you all any can had her was one our out has have him his
    how its may new now old see she too use way who did get let put say why yes yet
    about after again also because been before being both could does doing done each
    from further goes going into just like made make many more most much must need
    only other over please same should some such than thank thanks that their them
    then there these they this those through under until very want were what when
    where which while will with would your yours
    """.split()  # noqa: SIM905 - a block of words reads better than a list of strings
)


def terms(text: object) -> list[str]:
    """The distinct search words of ``text``, first-seen order, at most MAX_TERMS.

    Never raises: what is no text has no terms.
    """
    if not isinstance(text, str):
        return []
    found: list[str] = []
    for word in _WORD.findall(text.lower()):
        if len(word) >= MIN_CHARS and word not in _STOP and word not in found:
            found.append(word)
    return found[:MAX_TERMS]


def search_terms(text: object) -> str:
    """An FTS5 ``MATCH`` text: each term quoted, joined with OR; "" for none.

    Words hold only letters and digits, so no text can add a query operator.
    """
    return " OR ".join(f'"{term}"' for term in terms(text))


# A word or number, with "." or "'" inside it: "3.12", "file.py", "don't".
_TOKEN = re.compile(r"[^\W_]+(?:['’.][^\W_]+)*")
# Words that turn what a note says around; two notes that differ in them differ.
_TURNS = frozenset(
    """
    not no never dont doesnt isnt cannot cant wont without avoid always only
    before after until unless instead except
    """.split()  # noqa: SIM905
)
# Notes of fewer words than this that each have a word of their own say different
# things ("Frontend tests: npm test" and "Backend tests: npm test").
SHORT_NOTE = 8


def _words(text: str) -> list[str]:
    """Every word and number of ``text``, as the duplicate check compares them.

    Unlike the search terms, none is left out: "not", "do", "3.11" and "q" decide
    what a note says.
    """
    found = _TOKEN.findall(text.lower())
    return [word.replace("'", "").replace("’", "") for word in found]


def _is_number(token: str) -> bool:
    return any(char.isdigit() for char in token)


def similarity(first: str, second: str) -> float:
    """How alike two notes are, 0 to 1: shared words over all words of both.

    0 when they differ in a word that turns the meaning (not, never, before, after,
    only...) or in a number or version, and when they are short and each has a
    word the other lacks.
    """
    words, others = _words(first), _words(second)
    one, other = set(words), set(others)
    union = one | other
    # Counted: "do not ... did not" is not "... did not".
    if not union or sorted(w for w in words if w in _TURNS) != sorted(
        w for w in others if w in _TURNS
    ):
        return 0.0
    if {t for t in one if _is_number(t)} != {t for t in other if _is_number(t)}:
        return 0.0
    if len(union) < SHORT_NOTE and one - other and other - one:
        return 0.0
    return len(one & other) / len(union)
