from collections.abc import Callable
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


@dataclass(frozen=True)
class SearchReply:
    results: list[dict[str, str]]  # title, url and content of each result
    error: str | None = None  # why there are no results, if the search failed


# What the code calls to search the web: the query and the most results wanted.
Search = Callable[[str, int], SearchReply]


class CodeSession(Protocol):
    """Runs code and keeps Python's variables between calls.

    `search` answers the searches the code makes while it runs. The time they take
    does not count towards `timeout`.
    """

    def run(
        self, language: str, code: str, timeout: int, search: Search
    ) -> CodeResult: ...
