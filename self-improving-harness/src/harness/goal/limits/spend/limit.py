from dataclasses import dataclass

from harness.goal.model import Progress


@dataclass(frozen=True)
class SpendLimit:
    dollars: float
    price_known: bool

    def describe(self) -> str:
        if not self.price_known:
            return "spend not enforced (price unknown)"
        return f"${self.dollars:.2f}"

    def reached(self, progress: Progress) -> str | None:
        if progress.spent is None or progress.spent < self.dollars:
            return None
        return f"reached the limit of {self.describe()}"
