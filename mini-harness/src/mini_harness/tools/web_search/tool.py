from typing import Annotated, Any, Protocol

import requests
from langchain_core.tools import BaseTool, tool
from pydantic import Field
from tavily.errors import BadRequestError, ForbiddenError, UsageLimitExceededError
from tavily.errors import TimeoutError as TavilyTimeoutError

from mini_harness.tools.errors import ToolError

# Tavily's errors share no base class, so they are listed. InvalidAPIKeyError is
# left out on purpose: the model can't fix a wrong key, so the session ends with it.
TAVILY_FAILURES = (
    UsageLimitExceededError,
    BadRequestError,
    ForbiddenError,
    TavilyTimeoutError,
)
MAX_RESULTS = 10  # most results one search may ask for


class SearchClient(Protocol):
    """A web search service; tavily.TavilyClient fits this."""

    def search(self, query: str, *, max_results: int) -> dict[str, Any]: ...


def web_search_tool(client: SearchClient) -> BaseTool:
    @tool
    def web_search(
        query: str, max_results: Annotated[int, Field(ge=1, le=MAX_RESULTS)] = 5
    ) -> str:
        """Search the web and return the title, URL and a snippet of each result.

        Use it for current facts you cannot find in the workspace.
        """
        return format_results(search_web(client, query, max_results))

    return web_search


def search_web(
    client: SearchClient, query: str, max_results: int
) -> list[dict[str, str]]:
    """Search the web. Each result has a title, a url and a content snippet.

    Raises ToolError if the search fails in a way the model can work around.
    """
    try:
        response = client.search(query, max_results=max_results)
    except TAVILY_FAILURES as error:
        raise ToolError(
            f"web search failed ({type(error).__name__}): {error}"
        ) from error
    except requests.RequestException as error:
        # Only the type: the text of an InvalidHeader error quotes the API key.
        raise ToolError(f"web search failed ({type(error).__name__})") from error
    return [
        {name: result[name] for name in ("title", "url", "content")}
        for result in response["results"]
    ]


def format_results(results: list[dict[str, str]]) -> str:
    if not results:
        return "No results."
    return "\n\n".join(
        f"{number}. {result['title']}\n   {result['url']}\n   {result['content']}"
        for number, result in enumerate(results, start=1)
    )
