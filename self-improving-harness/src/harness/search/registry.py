"""The search backends by name. A new backend is a folder and one entry here."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass

from harness.search.model import SearchFn
from harness.search.tavily.client import make_search


@dataclass(frozen=True)
class Backend:
    key_var: str  # the environment variable that holds its API key
    make: Callable[[str], SearchFn]  # the key in, a search function out


BACKENDS: dict[str, Backend] = {"tavily": Backend("TAVILY_API_KEY", make_search)}
DEFAULT_BACKEND = "tavily"


def build_search(
    environ: Mapping[str, str], backend: str = DEFAULT_BACKEND
) -> SearchFn | None:
    """The backend's search function, or None if its key is missing or empty.

    ``environ`` is passed in, so that nothing here reads the process environment.
    """
    chosen = BACKENDS.get(backend)
    if chosen is None:
        return None
    key = environ.get(chosen.key_var, "").strip()
    return chosen.make(key) if key else None
