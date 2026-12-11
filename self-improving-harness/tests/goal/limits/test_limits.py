import pytest

from harness.goal.limits.registry import build_limits
from harness.goal.model import Progress


@pytest.mark.parametrize(
    ("progress", "hit"),
    [
        (Progress(rounds=4), None),
        (Progress(rounds=5), "5 rounds"),
        (Progress(spent=0.24), None),
        (Progress(spent=0.25), "$0.25"),
        (Progress(seconds=899), None),
        (Progress(seconds=900), "15 minutes"),
    ],
)
def test_each_limit_stops_at_its_value(progress: Progress, hit: str | None) -> None:
    found = [why for limit in build_limits(True) if (why := limit.reached(progress))]

    assert (found == []) if hit is None else (len(found) == 1 and hit in found[0])


def test_without_a_price_spend_is_not_enforced_and_says_so() -> None:
    limits = build_limits(False)

    assert any("not enforced" in limit.describe() for limit in limits)
    assert [limit.reached(Progress(spent=None)) for limit in limits] == [None] * 3
    assert any(limit.reached(Progress(rounds=5, spent=None)) for limit in limits)


def test_an_unknown_cost_makes_the_total_unknown() -> None:
    progress = Progress()

    for cost in (0.1, None, 0.1):
        progress.charge(cost)

    assert progress.spent is None
