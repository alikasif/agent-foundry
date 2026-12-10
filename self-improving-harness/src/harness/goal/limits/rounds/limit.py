from dataclasses import dataclass

from harness.goal.model import Progress


@dataclass(frozen=True)
class RoundLimit:
    rounds: int

    def describe(self) -> str:
        return f"{self.rounds} rounds"

    def reached(self, progress: Progress) -> str | None:
        if progress.rounds < self.rounds:
            return None
        return f"reached the limit of {self.describe()}"
