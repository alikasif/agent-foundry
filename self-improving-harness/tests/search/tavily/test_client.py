import http.server
import io
import json
import threading
from email.message import Message
from typing import Any
from urllib import error, request

import pytest

from harness.search.model import Hit, SearchError
from harness.search.tavily import client
from harness.search.tavily.client import make_search, post_json

KEY = "tvly-test-0123456789"
BODY_TEXT = "account acme-corp is over its plan, key tvly-test-0123456789"

# Shaped like the real POST /search reply (basic depth); fields we ignore stay.
SAMPLE = json.loads("""
{"query": "adk plugin before_tool_callback",
 "follow_up_questions": null,
 "answer": null,
 "images": [],
 "results": [
  {"url": "https://google.github.io/adk-docs/callbacks/",
   "title": "Callbacks - Agent Development Kit",
   "content": "Callbacks are hooks into the agent run ...",
   "score": 0.91, "raw_content": null},
  {"url": "https://github.com/google/adk-python/issues/1",
   "title": "before_tool_callback issue",
   "content": "The callback is called with tool, args, tool_context.",
   "score": 0.55, "raw_content": null}
 ],
 "response_time": 1.2,
 "request_id": "abc"}
""")


class Posts:
    """A fake POST: records what it was given and answers or raises."""

    def __init__(self, reply: Any = None, raises: Exception | None = None) -> None:
        self.reply = reply
        self.raises = raises
        self.calls: list[tuple[str, dict, dict, float]] = []

    def __call__(self, url: str, headers: dict, body: dict, timeout: float) -> Any:
        self.calls.append((url, headers, body, timeout))
        if self.raises is not None:
            raise self.raises
        return self.reply


def search_with(post: Posts, query: str = "q") -> list[Hit]:
    return make_search(KEY, post)(query)


def test_one_query_is_one_post_with_the_documented_body() -> None:
    post = Posts(SAMPLE)

    search_with(post, "how to hook tools")

    [(url, headers, body, timeout)] = post.calls
    assert url == "https://api.tavily.com/search"
    assert headers["Authorization"] == f"Bearer {KEY}"
    assert headers["Content-Type"] == "application/json"
    assert body == {
        "query": "how to hook tools",
        "search_depth": "basic",
        "max_results": 5,
        "topic": "general",
        "include_answer": False,
    }
    assert timeout == 15


def test_the_key_is_not_in_the_body() -> None:
    post = Posts(SAMPLE)

    search_with(post)

    assert KEY not in json.dumps(post.calls[0][2])


def test_the_reply_becomes_hits() -> None:
    hits = search_with(Posts(SAMPLE))

    assert hits == [
        Hit(
            "Callbacks - Agent Development Kit",
            "https://google.github.io/adk-docs/callbacks/",
            "Callbacks are hooks into the agent run ...",
            0.91,
        ),
        Hit(
            "before_tool_callback issue",
            "https://github.com/google/adk-python/issues/1",
            "The callback is called with tool, args, tool_context.",
            0.55,
        ),
    ]


def test_a_result_without_a_url_is_skipped_and_gaps_are_filled() -> None:
    reply = {"results": [{"title": "no url"}, {"url": "https://a.com/x"}]}

    assert search_with(Posts(reply)) == [Hit("", "https://a.com/x", "", 0.0)]


def test_no_results_is_an_empty_list() -> None:
    assert search_with(Posts({"results": []})) == []


def http_error(code: int) -> error.HTTPError:
    return error.HTTPError(
        "https://api.tavily.com/search",
        code,
        "Unauthorized",
        Message(),
        io.BytesIO(b"x"),
    )


@pytest.mark.parametrize(
    ("raised", "message"),
    [
        (http_error(401), "HTTP 401"),
        (http_error(429), "HTTP 429"),
        (TimeoutError(BODY_TEXT), "timeout"),
        (error.URLError(TimeoutError(BODY_TEXT)), "timeout"),
        (error.URLError(BODY_TEXT), "network error"),
        (OSError(BODY_TEXT), "network error"),
        (json.JSONDecodeError(BODY_TEXT, "{}", 0), "bad response"),
        (RuntimeError(BODY_TEXT), "bad response"),
    ],
)
def test_a_failure_is_a_short_generic_message(raised: Exception, message: str) -> None:
    with pytest.raises(SearchError) as caught:
        search_with(Posts(raises=raised))

    assert str(caught.value) == message
    assert "acme" not in str(caught.value)
    assert KEY not in str(caught.value)


@pytest.mark.parametrize(
    "reply",
    [None, [], "text", {"results": "no"}, {"detail": BODY_TEXT}, {"results": [5]}],
)
def test_a_reply_of_another_shape_is_a_bad_response(reply: Any) -> None:
    with pytest.raises(SearchError) as caught:
        search_with(Posts(reply))

    assert str(caught.value) == "bad response"


def test_the_default_post_sends_json_with_the_bearer_header(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen: dict = {}

    def urlopen(req: request.Request, timeout: float) -> io.BytesIO:
        seen.update(
            req=req,
            data=json.loads(req.data),  # type: ignore[arg-type]
            timeout=timeout,
        )
        return io.BytesIO(b'{"results": []}')

    monkeypatch.setattr(client._OPENER, "open", urlopen)

    reply = post_json(
        "https://api.tavily.com/search",
        {"Authorization": "Bearer k", "Content-Type": "application/json"},
        {"query": "q"},
        15,
    )

    req = seen["req"]
    assert reply == {"results": []}
    assert req.get_method() == "POST"
    assert req.get_header("Authorization") == "Bearer k"
    assert seen["data"] == {"query": "q"}
    assert seen["timeout"] == 15


class _Hits:
    """A loopback server that records what it was asked, and answers with ``code``."""

    def __init__(self, code: int, location: str = "") -> None:
        self.seen: list[dict[str, str]] = []
        outer = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_POST(self) -> None:
                # Read the request first: answering with its body unread makes
                # Windows reset the connection before the client sees the reply.
                self.rfile.read(int(self.headers.get("Content-Length", 0)))
                outer.seen.append(dict(self.headers))
                self.send_response(code)
                if location:
                    self.send_header("Location", location)
                body = b"secret provider text"
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, format: str, *args: Any) -> None:
                pass

        self.server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}/search"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self) -> None:
        self.server.shutdown()
        self.server.server_close()


def test_a_redirect_is_refused_and_the_key_goes_nowhere_else() -> None:
    target = _Hits(200)
    first = _Hits(301, target.url)
    headers = {"Authorization": f"Bearer {KEY}", "Content-Type": "application/json"}
    try:
        with pytest.raises(SearchError) as caught:
            make_search(KEY, lambda u, h, b, t: post_json(first.url, h, b, t))("q")
        assert str(caught.value) == "HTTP 301"
        assert "secret provider text" not in str(caught.value)
        assert len(first.seen) == 1
        assert first.seen[0]["Authorization"] == headers["Authorization"]
        assert target.seen == []
    finally:
        first.close()
        target.close()
