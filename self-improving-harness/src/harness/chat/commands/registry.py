"""What a chat command is, what it may use, and how a line finds it."""

import signal
from collections.abc import Callable, Coroutine, Generator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any, Protocol

from rich.console import Console

from harness.agent.session import ChatSession
from harness.chat.meter import Meter
from harness.chat.notes import NoteCommands
from harness.trace.writer import TraceWriter
from harness.workspace.changes import Change


class ChatContext(Protocol):
    """The chat, as a command sees it."""

    console: Console
    trace: TraceWriter
    meter: Meter
    notes: NoteCommands

    @property
    def session(self) -> ChatSession: ...

    def say(self, message: str) -> None: ...

    def ask(self, question: str) -> bool:
        """A [y/N] question."""
        ...

    def prompt(self, text: str) -> str | None:
        """A line from the user, also while ``wait`` runs. None: Ctrl+C or EOF."""
        ...

    def wait[T](self, work: Coroutine[Any, Any, T]) -> T:
        """Run ``work`` as a turn: Ctrl+C cancels it, raising KeyboardInterrupt."""
        ...

    def changes(self) -> list[Change] | None:
        """What changed in the copy, or None if that cannot be told."""
        ...

    def restart(self) -> None:
        """Close the session and open a new one."""
        ...

    def help_lines(self) -> list[str]: ...


@dataclass(frozen=True)
class Command:
    name: str  # "/diff"
    help: str  # its line in /help
    run: Callable[[ChatContext, str], None]  # gets the text after the name
    takes_argument: bool = False


class CommandRegistry:
    def __init__(self, commands: Sequence[Command]) -> None:
        self._commands: dict[str, Command] = {}
        for command in commands:
            if command.name in self._commands:
                raise ValueError(f"two commands are named {command.name}")
            self._commands[command.name] = command

    def dispatch(self, context: ChatContext, line: str) -> bool:
        """Run the command ``line`` names. False: there is no such command."""
        name, _, argument = line.partition(" ")
        argument = argument.strip()
        command = self._commands.get(name)
        if command is None or (argument and not command.takes_argument):
            return False
        command.run(context, argument)
        return True

    def help_lines(self) -> list[str]:
        return [command.help for command in self._commands.values()]


def builtin_commands() -> list[Command]:
    """The commands every chat has, in /help order."""
    # Imported here because each of these modules imports this one.
    from harness.chat.commands import files, info, memory

    return [
        info.HELP,
        files.DIFF,
        files.APPLY,
        files.RESET,
        info.USAGE,
        info.PLAN,
        memory.MEMORY,
        memory.FORGET,
    ]


@contextmanager
def _on_sigint(handler: Any) -> Generator[None]:
    previous = signal.signal(signal.SIGINT, handler)
    try:
        yield
    finally:
        signal.signal(signal.SIGINT, previous)
