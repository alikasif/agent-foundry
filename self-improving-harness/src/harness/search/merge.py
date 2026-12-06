"""Several queries' results as one list: no duplicate URLs, the best first."""

from dataclasses import dataclass
from urllib.parse import urlsplit

from harness.search.model import Hit

MAX_RESULTS = 8
SNIPPET_CHARS = 400


def normalize(url: str) -> str:
    """The URL as compared: no fragment, no trailing slash, host in lower case."""
    try:
        parts = urlsplit(url.strip())
    except ValueError:  # an odd URL from the web: compare it as it is
        return url.strip()
    query = f"?{parts.query}" if parts.query else ""
    return f"{parts.scheme.lower()}://{parts.netloc.lower()}{parts.path.rstrip('/')}{query}"


@dataclass
class _Entry:
    best: Hit
    found_by: int = 1


def merge(per_query: list[list[Hit]]) -> list[dict]:
    """One dict per distinct URL: ``title``, ``url``, ``snippet``, ``found_by``.

    Ranked by how many queries found the URL, then by its best score; ties keep
    the order in which the URLs were first seen. At most ``MAX_RESULTS``.
    """
    entries: dict[str, _Entry] = {}
    for hits in per_query:
        seen: set[str] = set()
        for found in hits:
            key = normalize(found.url)
            if key in seen:  # twice in one query still counts as one query
                continue
            seen.add(key)
            entry = entries.get(key)
            if entry is None:
                entries[key] = _Entry(found)
                continue
            entry.found_by += 1
            if found.score > entry.best.score:
                entry.best = found
    ranked = sorted(
        entries.values(), key=lambda e: (-e.found_by, -e.best.score)
    )  # sorted is stable
    return [
        {
            "title": entry.best.title,
            "url": entry.best.url,
            "snippet": " ".join(entry.best.content.split())[:SNIPPET_CHARS],
            "found_by": entry.found_by,
        }
        for entry in ranked[:MAX_RESULTS]
    ]
