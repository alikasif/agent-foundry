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


@dataclass(frozen=True)
class CodeResult:
    stdout: str
    stderr: str
    exception: str | None  # the traceback, or why the code could not run
    final: str | None  # what FINAL was called with, if it was


class CodeSession(Protocol):
    """Runs code and keeps Python's variables between calls."""

    def run(self, language: str, code: str, timeout: int) -> CodeResult: ...
