"""Tokens used by model calls, and how they are written."""

from dataclasses import dataclass


@dataclass
class Usage:
    """Model calls and their tokens. ``output`` holds reasoning tokens too."""

    calls: int = 0
    prompt: int = 0
    output: int = 0
    cached: int = 0  # part of ``prompt``

    def add(self, prompt: int, output: int, cached: int) -> None:
        """Count one more model call."""
        self.calls += 1
        self.prompt += prompt
        self.output += output
        self.cached += cached

    def merge(self, other: "Usage") -> None:
        self.calls += other.calls
        self.prompt += other.prompt
        self.output += other.output
        self.cached += other.cached


def format_tokens(count: int) -> str:
    return f"{count:,}"


def format_cost(cost: float | None) -> str:
    """Dollars to the tenth of a cent; ``$?`` if the price is unknown."""
    if cost is None:
        return "$?"
    if 0 < cost < 0.001:
        return "<$0.001"
    return f"${cost:.3f}"


def format_duration(seconds: float) -> str:
    whole = int(seconds)
    minutes, rest = divmod(whole, 60)
    return f"{minutes}m {rest}s" if minutes else f"{rest}s"
