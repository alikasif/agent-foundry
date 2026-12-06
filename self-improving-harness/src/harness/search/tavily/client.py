"""One query to Tavily's search API (POST https://api.tavily.com/search)."""

import json
from collections.abc import Callable
from typing import Any
from urllib import error, request

from harness.search.model import Hit, SearchError, SearchFn

_URL = "https://api.tavily.com/search"
_TIMEOUT_S = 15
_RESULTS = 5


class _NoRedirects(request.HTTPRedirectHandler):
    """urllib would send the ``Authorization`` header on to the redirect target."""

    def redirect_request(self, *args: Any, **kwargs: Any) -> None:
        return None  # the 3xx then surfaces as an ``HTTPError``


_OPENER = request.build_opener(_NoRedirects)

# Takes the URL, the headers, the JSON body and a timeout; returns the JSON it
# served. Tests give a fake.
Post = Callable[[str, dict[str, str], dict[str, Any], float], Any]


def post_json(
    url: str, headers: dict[str, str], body: dict[str, Any], timeout: float
) -> Any:
    """A JSON POST. The reply is parsed; failures are raised as they are."""
    data = json.dumps(body).encode("utf-8")
    req = request.Request(url, data=data, headers=headers, method="POST")
    with _OPENER.open(req, timeout=timeout) as reply:
        return json.loads(reply.read())


def _failure(raised: Exception) -> SearchError:
    """A message that says what went wrong and nothing the provider wrote.

    It reads the status code and the kind of the exception only, never its text
    or the body of an HTTP error: those can carry account details or the key.
    """
    if isinstance(raised, error.HTTPError):
        return SearchError(f"HTTP {raised.code}")
    if isinstance(raised, error.URLError):
        slow = isinstance(raised.reason, TimeoutError)
        return SearchError("timeout" if slow else "network error")
    if isinstance(raised, TimeoutError):
        return SearchError("timeout")
    if isinstance(raised, OSError):
        return SearchError("network error")
    return SearchError("bad response")


def _hits(reply: Any) -> list[Hit]:
    try:
        found = reply["results"]
        if not isinstance(found, list):
            raise TypeError("results")
        return [
            Hit(
                title=str(item.get("title") or ""),
                url=url,
                content=str(item.get("content") or ""),
                score=float(item.get("score") or 0),
            )
            for item in found
            if isinstance(url := item.get("url"), str) and url
        ]
    except (TypeError, ValueError, KeyError, AttributeError):
        raise SearchError("bad response") from None


def make_search(key: str, post: Post = post_json) -> SearchFn:
    """A search function that spends one Tavily credit per call."""
    headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}

    def search(query: str) -> list[Hit]:
        body = {
            "query": query,
            "search_depth": "basic",
            "max_results": _RESULTS,
            "topic": "general",
            "include_answer": False,
        }
        try:
            reply = post(_URL, headers, body, _TIMEOUT_S)
        except Exception as raised:  # noqa: BLE001 - mapped to a generic message
            raise _failure(raised) from None
        return _hits(reply)

    return search
