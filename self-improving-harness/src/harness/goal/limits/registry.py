"""Every limit a goal runs under. A new limit is a folder here and one entry below."""

from harness.goal.limits.elapsed.limit import TimeLimit
from harness.goal.limits.rounds.limit import RoundLimit
from harness.goal.limits.spend.limit import SpendLimit
from harness.goal.ports import Limit


def build_limits(price_known: bool) -> list[Limit]:
    return [RoundLimit(5), SpendLimit(0.25, price_known), TimeLimit(900)]
