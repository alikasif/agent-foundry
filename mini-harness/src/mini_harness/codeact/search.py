from collections.abc import Callable

from mini_harness.agent.text import clean_text
from mini_harness.sandbox.base import SearchReply
from mini_harness.tools.errors import ToolError
from mini_harness.tools.web_search.tool import MAX_RESULTS, SearchClient, search_web

SEARCH_LIMIT = 20  # searches in one block
MAX_QUERY_CHARS = 1000  # a search shows only 80, so a long query would go unseen


class BlockSearch:
    """The searches one block makes: checked, counted, shown, and answered.

    Callable as a `Search`. Make a new one for each block, so each gets its own count.
    """

    def __init__(self, client: SearchClient, searched: Callable[[str], None]) -> None:
        self._client = client
        self._searched = searched
        self._count = 0

    def __call__(self, query: str, max_results: int) -> SearchReply:
        """Search, or say why not. A refused call does not count as a search."""
        if not 1 <= max_results <= MAX_RESULTS:
            return SearchReply([], f"max_results must be from 1 to {MAX_RESULTS}")
        if len(query) > MAX_QUERY_CHARS:
            return SearchReply([], f"a query is at most {MAX_QUERY_CHARS:,} characters")
        if self._count >= SEARCH_LIMIT:
            return SearchReply([], f"at most {SEARCH_LIMIT} searches in one block")
        self._count += 1
        query = clean_text(query)
        self._searched(query)
        try:
            return SearchReply(search_web(self._client, query, max_results))
        except ToolError as error:
            return SearchReply([], str(error))
