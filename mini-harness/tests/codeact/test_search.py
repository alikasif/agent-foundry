import pytest
import requests
from tavily.errors import BadRequestError, InvalidAPIKeyError, UsageLimitExceededError

from mini_harness.codeact.search import MAX_QUERY_CHARS, BlockSearch
from mini_harness.sandbox.base import SearchReply
from tests.fakes import FakeSearch

RESULT = {"title": "Python", "url": "https://python.org", "content": "3.14"}


def make_search(
    client: FakeSearch | None = None,
) -> tuple[BlockSearch, FakeSearch, list[str]]:
    """A BlockSearch, the client behind it, and the queries it showed."""
    shown: list[str] = []
    client = client or FakeSearch({"results": [RESULT]})
    return BlockSearch(client, shown.append), client, shown


def test_results_come_back_as_a_list_of_dicts():
    search, client, _ = make_search()

    assert search("python release", 3) == SearchReply([RESULT])
    assert client.searches == [("python release", 3)]


class OrderedClient:
    """A search client that notes in `order` when it is asked."""

    def __init__(self, order: list[str]) -> None:
        self._order = order

    def search(self, query: str, *, max_results: int) -> dict[str, list[object]]:
        self._order.append(f"searched {query}")
        return {"results": []}


def test_each_query_is_shown_before_it_is_searched():
    order: list[str] = []
    search = BlockSearch(OrderedClient(order), lambda q: order.append(f"shown {q}"))

    search("a", 5)

    assert order == ["shown a", "searched a"]


def test_a_lone_surrogate_in_the_query_is_replaced_before_it_is_shown_or_sent():
    search, client, shown = make_search()

    search("a\ud800b", 5)

    assert shown == ["a\ufffdb"]
    assert client.searches == [("a\ufffdb", 5)]


def test_a_failed_search_is_an_error_reply_the_code_can_read():
    client = FakeSearch(error=UsageLimitExceededError("plan limit reached"))
    search, _, _ = make_search(client)

    reply = search("x", 5)

    assert reply.results == []
    assert reply.error is not None
    assert "web search failed" in reply.error
    assert "plan limit reached" in reply.error


def test_a_rejected_key_ends_the_program_and_is_not_an_error_reply():
    search, _, _ = make_search(FakeSearch(error=InvalidAPIKeyError("Unauthorized")))

    with pytest.raises(InvalidAPIKeyError):
        search("x", 5)


def test_a_failed_request_does_not_quote_the_key():
    error = requests.exceptions.InvalidHeader("Authorization: Bearer tvly-secret")
    search, _, _ = make_search(FakeSearch(error=error))

    reply = search("x", 5)

    assert reply.error == "web search failed (InvalidHeader)"


@pytest.mark.parametrize("count", [0, 11, -1])
def test_max_results_out_of_range_is_an_error_and_nothing_is_searched(count: int):
    search, client, shown = make_search()

    reply = search("x", count)

    assert reply.results == []
    assert reply.error is not None
    assert "max_results" in reply.error
    assert client.searches == []
    assert shown == []


@pytest.mark.parametrize("count", [1, 10])
def test_the_ends_of_the_range_are_allowed(count: int):
    search, client, _ = make_search()

    assert search("x", count).error is None
    assert client.searches == [("x", count)]


def test_the_twenty_first_search_of_a_block_is_refused():
    search, client, shown = make_search()

    replies = [search(f"q{number}", 5) for number in range(21)]

    assert [reply.error for reply in replies[:20]] == [None] * 20
    assert replies[20].results == []
    assert replies[20].error is not None
    assert "20" in replies[20].error
    assert len(client.searches) == 20
    assert len(shown) == 20


def test_refused_calls_do_not_count_towards_the_twenty():
    search, client, _ = make_search()

    for _ in range(30):
        search("x", 0)
    replies = [search("x", 5) for _ in range(20)]

    assert all(reply.error is None for reply in replies)
    assert len(client.searches) == 20


def test_failed_searches_count_towards_the_twenty():
    client = FakeSearch(error=BadRequestError("bad"))
    search, _, _ = make_search(client)

    for _ in range(25):
        search("x", 5)

    assert len(client.searches) == 20


def test_each_block_has_its_own_twenty():
    client = FakeSearch({"results": []})
    first = BlockSearch(client, lambda query: None)
    second = BlockSearch(client, lambda query: None)

    for _ in range(21):
        first("x", 5)

    assert second("x", 5).error is None


def test_a_query_over_the_limit_is_an_error_and_nothing_is_searched_or_shown():
    search, client, shown = make_search()

    reply = search("x" * (MAX_QUERY_CHARS + 1), 5)

    assert reply.results == []
    assert reply.error is not None
    assert "1,000" in reply.error
    assert client.searches == []
    assert shown == []


def test_a_query_of_exactly_the_limit_is_searched():
    search, client, _ = make_search()

    assert search("x" * MAX_QUERY_CHARS, 5).error is None
    assert len(client.searches) == 1


def test_refused_long_queries_do_not_count_towards_the_twenty():
    search, client, _ = make_search()

    for _ in range(30):
        search("x" * (MAX_QUERY_CHARS + 1), 5)
    replies = [search("x", 5) for _ in range(20)]

    assert all(reply.error is None for reply in replies)
    assert len(client.searches) == 20
