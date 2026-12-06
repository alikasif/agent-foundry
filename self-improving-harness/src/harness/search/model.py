"""What every backend returns, and the one error it may raise."""

from collections.abc import Callable
from dataclasses import dataclass


class SearchError(Exception):
    """A query failed. The message is short and generic, safe to show the model.

    It never holds a response body or any text the provider sent.
    """


@dataclass(frozen=True)
class Hit:
    """One result of one query."""

    title: str
    url: str
    content: str
    score: float


# One query in, its hits out. It blocks, so callers run it off the event loop.
# It raises ``SearchError`` and nothing else.
SearchFn = Callable[[str], list[Hit]]
