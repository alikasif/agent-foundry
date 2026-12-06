import pytest

from harness.search.model import Hit, SearchFn
from harness.search.registry import BACKENDS, DEFAULT_BACKEND, Backend, build_search


def test_tavily_is_the_default_and_the_only_backend() -> None:
    assert DEFAULT_BACKEND == "tavily"
    assert list(BACKENDS) == ["tavily"]
    assert BACKENDS["tavily"].key_var == "TAVILY_API_KEY"


def test_without_a_key_there_is_no_search() -> None:
    assert build_search({}) is None
    assert build_search({"TAVILY_API_KEY": ""}) is None
    assert build_search({"TAVILY_API_KEY": "   "}) is None


def test_with_a_key_there_is_a_search() -> None:
    assert callable(build_search({"TAVILY_API_KEY": "tvly-abc"}))


def test_the_backend_gets_the_key_without_spaces(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    keys: list[str] = []

    def make(key: str) -> SearchFn:
        keys.append(key)
        return lambda query: [Hit("A", "https://a.com", "", 0.0)]

    monkeypatch.setitem(BACKENDS, "tavily", Backend("TAVILY_API_KEY", make))

    search = build_search({"TAVILY_API_KEY": " tvly-abc "})

    assert search is not None
    assert search("q") == [Hit("A", "https://a.com", "", 0.0)]
    assert keys == ["tvly-abc"]


def test_an_unknown_backend_has_no_search() -> None:
    assert build_search({"TAVILY_API_KEY": "tvly-abc"}, backend="other") is None
