import pytest
import requests
from pydantic import ValidationError
from tavily.errors import (
    BadRequestError,
    ForbiddenError,
    InvalidAPIKeyError,
    UsageLimitExceededError,
)
from tavily.errors import TimeoutError as TavilyTimeoutError

from mini_harness.tools.errors import ToolError
from mini_harness.tools.web_search.tool import search_web, web_search_tool
from tests.fakes import FakeSearch


def test_results_show_title_url_and_snippet():
    search = FakeSearch(
        {
            "results": [
                {
                    "title": "Python 3.14",
                    "url": "https://python.org/3.14",
                    "content": "New.",
                },
                {
                    "title": "Release notes",
                    "url": "https://docs.python.org",
                    "content": "More.",
                },
            ]
        }
    )

    result = web_search_tool(search).invoke({"query": "python release"})

    assert result == (
        "1. Python 3.14\n"
        "   https://python.org/3.14\n"
        "   New.\n"
        "\n"
        "2. Release notes\n"
        "   https://docs.python.org\n"
        "   More."
    )


def test_max_results_is_passed_on():
    search = FakeSearch()

    web_search_tool(search).invoke({"query": "cats", "max_results": 3})
    web_search_tool(search).invoke({"query": "dogs"})

    assert search.searches == [("cats", 3), ("dogs", 5)]


@pytest.mark.parametrize("count", [0, 11])
def test_max_results_out_of_range_is_rejected(count: int):
    search = FakeSearch()

    with pytest.raises(ValidationError):
        web_search_tool(search).invoke({"query": "cats", "max_results": count})

    assert search.searches == []


def test_no_results_says_so():
    result = web_search_tool(FakeSearch({"results": []})).invoke({"query": "zzz"})

    assert result == "No results."


@pytest.mark.parametrize(
    "error",
    [
        UsageLimitExceededError("plan limit reached"),
        BadRequestError("query too long"),
        ForbiddenError("not allowed"),
        TavilyTimeoutError(60),
    ],
    ids=lambda error: type(error).__name__,
)
def test_search_failures_are_tool_errors(error: Exception):
    with pytest.raises(ToolError, match="web search failed") as raised:
        web_search_tool(FakeSearch(error=error)).invoke({"query": "x"})

    assert str(error) in str(raised.value)


def test_a_failed_request_names_only_the_error_type_so_it_cannot_quote_a_key():
    # requests quotes the whole header, key included, in this error's text.
    error = requests.exceptions.InvalidHeader(
        "Invalid return character in header: Authorization: Bearer tvly-secret\r\n"
    )

    with pytest.raises(ToolError) as raised:
        web_search_tool(FakeSearch(error=error)).invoke({"query": "x"})

    assert str(raised.value) == "web search failed (InvalidHeader)"


def test_invalid_key_propagates():
    search = FakeSearch(error=InvalidAPIKeyError("Unauthorized"))

    with pytest.raises(InvalidAPIKeyError):
        web_search_tool(search).invoke({"query": "x"})


def test_search_web_keeps_only_title_url_and_content():
    search = FakeSearch(
        {
            "results": [
                {"title": "A", "url": "https://a.test", "content": "a", "score": 0.9}
            ],
            "answer": None,
        }
    )

    results = search_web(search, "cats", 3)

    assert results == [{"title": "A", "url": "https://a.test", "content": "a"}]
    assert search.searches == [("cats", 3)]


def test_search_web_raises_a_tool_error_when_the_search_fails():
    with pytest.raises(ToolError, match="web search failed"):
        search_web(FakeSearch(error=BadRequestError("query too long")), "x", 5)
