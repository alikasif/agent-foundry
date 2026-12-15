from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class CommandResult:
    exit_code: int
    output: str
    timed_out: bool


class Sandbox(Protocol):
    """A place to run shell commands that the agent can't use to harm the host."""

    def run(self, command: str, timeout: int) -> CommandResult: ...
