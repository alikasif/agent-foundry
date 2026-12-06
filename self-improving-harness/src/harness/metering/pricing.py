"""The list price of the model's pinned provider, and what usage costs at it."""

import json
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any
from urllib import parse, request

from harness.metering.usage import Usage

_ENDPOINTS = "https://openrouter.ai/api/v1/models/{model}/endpoints"
_TIMEOUT_S = 5

# Takes a URL, returns the JSON it served. Tests give a fake.
Fetch = Callable[[str], Any]


@dataclass(frozen=True)
class Price:
    """Dollars per token."""

    prompt: float
    completion: float
    cache_read: float


def fetch_json(url: str) -> Any:
    """A public GET. Nothing about the user or the project is sent."""
    with request.urlopen(request.Request(url), timeout=_TIMEOUT_S) as reply:
        return json.loads(reply.read())


def lookup_price(
    model_id: str, provider: str, fetch: Fetch = fetch_json
) -> Price | None:
    """The price of ``provider``'s endpoint, or None if it cannot be told.

    None for no pinned provider, no endpoint of that name, a failed request or
    an answer of another shape: the chat goes on, with dollars shown as ``$?``.
    It blocks: call it before the event loop runs.
    """
    if not provider:
        return None
    url = _ENDPOINTS.format(model=parse.quote(model_id, safe="/"))
    try:
        endpoints = fetch(url)["data"]["endpoints"]
        for endpoint in endpoints:
            if str(endpoint["provider_name"]).lower() == provider.lower():
                return _price(endpoint["pricing"])
    except Exception:  # noqa: BLE001 - any failure here means an unknown price
        return None
    return None


def _price(pricing: dict) -> Price:
    prompt = float(pricing["prompt"])
    cache = pricing.get("input_cache_read")
    return Price(
        prompt=prompt,
        completion=float(pricing["completion"]),
        cache_read=prompt if cache is None else float(cache),
    )


def cost(price: Price | None, usage: Usage) -> float | None:
    """Dollars, or None without a price."""
    if price is None:
        return None
    fresh = max(usage.prompt - usage.cached, 0)
    return (
        fresh * price.prompt
        + usage.cached * price.cache_read
        + usage.output * price.completion
    )
