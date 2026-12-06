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


def similarity(first: str, second: str) -> float:
    """Shared terms over all terms of both texts: 0 for none, 1 for the same set."""
    one, other = set(_all_terms(first)), set(_all_terms(second))
    union = one | other
    return len(one & other) / len(union) if union else 0.0


def _all_terms(text: str) -> list[str]:
    """Every term, without the cap on search words."""
    return [
        word
        for word in _WORD.findall(text.lower())
        if len(word) >= MIN_CHARS and word not in _STOP
    ]
