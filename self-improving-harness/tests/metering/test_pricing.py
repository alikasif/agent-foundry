import json

import pytest

from harness.metering.pricing import Price, cost, fetch_json, lookup_price
from harness.metering.usage import Usage

# Shaped like OpenRouter's GET /api/v1/models/<id>/endpoints: prices are strings
# of dollars per token. Other fields are left out.
SAMPLE = json.loads("""
{"data": {"id": "deepseek/deepseek-v4.1-flash-1017",
  "endpoints": [
    {"name": "DeepInfra | deepseek/deepseek-v4.1-flash-1017",
     "provider_name": "DeepInfra",
     "pricing": {"prompt": "0.0000003", "completion": "0.0000012",
                 "input_cache_read": "0.00000003"}},
    {"name": "Parasail | deepseek/deepseek-v4.1-flash-1017",
     "provider_name": "Parasail",
     "pricing": {"prompt": "0.00000014", "completion": "0.00000028",
                 "input_cache_read": "0.000000014", "request": "0"}}
  ]}}
""")
MODEL = "deepseek/deepseek-v4.1-flash-1017"


def test_the_pinned_provider_is_found_ignoring_case() -> None:
    urls: list[str] = []

    def fetch(url: str) -> dict:
        urls.append(url)
        return SAMPLE

    price = lookup_price(MODEL, "parasail", fetch)

    assert price == Price(prompt=1.4e-7, completion=2.8e-7, cache_read=1.4e-8)
    assert urls == [f"https://openrouter.ai/api/v1/models/{MODEL}/endpoints"]


def test_no_cache_price_means_cached_tokens_cost_the_prompt_price() -> None:
    data = {
        "data": {
            "endpoints": [
                {
                    "provider_name": "X",
                    "pricing": {"prompt": "0.000001", "completion": "0.000002"},
                }
            ]
        }
    }

    price = lookup_price(MODEL, "x", lambda url: data)

    assert price == Price(prompt=1e-6, completion=2e-6, cache_read=1e-6)


def _boom(url: str) -> dict:
    raise OSError("no network")


@pytest.mark.parametrize(
    ("provider", "fetch"),
    [
        ("", lambda url: SAMPLE),  # no provider pinned
        ("nobody", lambda url: SAMPLE),  # no endpoint of that name
        ("parasail", _boom),  # the request failed
        ("parasail", lambda url: {"data": {}}),  # not what was expected
        ("parasail", lambda url: []),
        (
            "parasail",
            lambda url: {
                "data": {
                    "endpoints": [
                        {"provider_name": "Parasail", "pricing": {"prompt": "free"}}
                    ]
                }
            },
        ),
    ],
    ids=["unpinned", "no-match", "failed", "no-endpoints", "not-a-dict", "bad-number"],
)
def test_an_unknown_price_is_none_and_never_raises(provider: str, fetch) -> None:
    assert lookup_price(MODEL, provider, fetch) is None


def test_cost_prices_cached_tokens_apart() -> None:
    price = Price(prompt=1e-6, completion=4e-6, cache_read=1e-7)
    usage = Usage(calls=3, prompt=1000, output=200, cached=400)

    # 600 x 1e-6 + 400 x 1e-7 + 200 x 4e-6
    assert cost(price, usage) == pytest.approx(0.00144)


def test_cost_without_a_price_is_none() -> None:
    assert cost(None, Usage(calls=1, prompt=5, output=5, cached=0)) is None


def test_cached_tokens_over_the_prompt_do_not_make_a_negative_cost() -> None:
    price = Price(prompt=1e-6, completion=0.0, cache_read=0.0)

    assert cost(price, Usage(calls=1, prompt=10, output=0, cached=50)) == 0.0


def test_fetch_json_reads_json_from_the_url(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from harness.metering import pricing

    seen: dict = {}

    class Reply:
        def __enter__(self):
            return self

        def __exit__(self, *_: object) -> None:
            return None

        def read(self) -> bytes:
            return b'{"a": 1}'

    def urlopen(request, timeout):
        seen["url"] = request.full_url
        seen["timeout"] = timeout
        return Reply()

    monkeypatch.setattr(pricing.request, "urlopen", urlopen)

    assert fetch_json("https://example.test/x") == {"a": 1}
    assert seen == {"url": "https://example.test/x", "timeout": 5}
