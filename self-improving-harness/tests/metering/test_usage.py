from harness.metering.usage import (
    Usage,
    format_cost,
    format_duration,
    format_tokens,
)


def test_add_counts_calls_and_tokens() -> None:
    usage = Usage()

    usage.add(100, 20, 40)
    usage.add(50, 5, 0)

    assert usage == Usage(calls=2, prompt=150, output=25, cached=40)


def test_merge_adds_two_totals() -> None:
    total = Usage(calls=1, prompt=10, output=2, cached=1)

    total.merge(Usage(calls=2, prompt=5, output=3, cached=0))

    assert total == Usage(calls=3, prompt=15, output=5, cached=1)


def test_tokens_have_thousands_separators() -> None:
    assert format_tokens(52130) == "52,130"
    assert format_tokens(0) == "0"


def test_cost_has_three_decimals_and_unknown_is_a_question_mark() -> None:
    assert format_cost(0.0192) == "$0.019"
    assert format_cost(12.5) == "$12.500"
    assert format_cost(0.0) == "$0.000"
    assert format_cost(0.0001) == "<$0.001"
    assert format_cost(None) == "$?"


def test_duration_in_seconds_and_minutes() -> None:
    assert format_duration(0.4) == "0s"
    assert format_duration(12.4) == "12s"
    assert format_duration(72) == "1m 12s"
    assert format_duration(3600) == "60m 0s"
