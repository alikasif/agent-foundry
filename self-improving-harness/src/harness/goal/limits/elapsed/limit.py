from dataclasses import dataclass

from harness.goal.model import Progress


@dataclass(frozen=True)
class TimeLimit:
    seconds: float

    def describe(self) -> str:
        return f"{self.seconds / 60:g} minutes"

    def reached(self, progress: Progress) -> str | None:
        if progress.seconds < self.seconds:
            return None
        return f"reached the limit of {self.describe()}"
