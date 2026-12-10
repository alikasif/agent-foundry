"""The chat: messages, commands, and the session behind them.

One event loop serves the whole chat. It runs only while there is work for the
session, so input is read synchronously, between turns.
"""

import asyncio
import logging
import signal
import time
from collections.abc import Callable, Coroutine, Sequence
from contextlib import AbstractAsyncContextManager, aclosing
from typing import Any

from rich.console import Console

from harness.agent.session import ChatSession, SandboxError
from harness.chat.commands.registry import (
    Command,
    CommandRegistry,
    _on_sigint,
    builtin_commands,
)
from harness.chat.memory_lines import MemoryLines
from harness.chat.meter import Meter
from harness.chat.notes import NoteCommands
from harness.chat.render import MARK, render_step, say
from harness.memory.store import MemoryStore
from harness.metering.estimate import History
from harness.metering.pricing import Price
from harness.trace.writer import TraceWriter
from harness.workspace.changes import Change, find_changes, walk
from harness.workspace.source import WorkspaceError, long_path

# The end of /help: what the chat loop does itself.
_LAST_HELP = (
    "/exit   leave",
    "Ctrl+C stops the running turn; at the prompt it leaves.",
)
# They print tracebacks and advice over the chat; its errors are shown as steps.
_NOISY = ("google_adk", "LiteLLM", "LiteLLM Router", "LiteLLM Proxy")

MakeSession = Callable[[], AbstractAsyncContextManager[ChatSession]]


def run_chat(
    make_session: MakeSession,
    console: Console,
    trace: TraceWriter,
    read_line: Callable[[str], str] = input,
    price: Price | None = None,
    history: History | None = None,
    memory: MemoryStore | None = None,
    project: str | None = None,
    extra_commands: Sequence[Command] = (),
) -> None:
    """Chat until the user leaves. The session is closed on every way out.

    ``memory`` and ``project`` (its key) are for ``/memory`` and ``/forget``.
    ``extra_commands`` are added to the built-in ones.

    Raises what ``make_session`` raises when a session cannot be opened, and
    ``KeyboardInterrupt`` if Ctrl+C stopped the first one from opening.
    """
    for name in _NOISY:
        logging.getLogger(name).setLevel(logging.CRITICAL + 1)
    commands = CommandRegistry([*builtin_commands(), *extra_commands])
    runner = asyncio.Runner()
    notes = NoteCommands(console, memory, project)
    chat = _Chat(
        runner,
        make_session,
        console,
        trace,
        read_line,
        price,
        history,
        notes,
        commands,
    )
    try:
        chat.run()
    finally:
        # A second Ctrl+C here would leave the container behind.
        with _on_sigint(signal.SIG_IGN):
            try:
                chat.close()
            finally:
                runner.close()


def _cancellable(runner: asyncio.Runner, work: Coroutine[Any, Any, None]) -> None:
    """Run ``work``; Ctrl+C cancels it and raises ``KeyboardInterrupt`` here.

    Only the first press cancels. Later ones are ignored, so that what ``work``
    does when cancelled (freezing or removing the container) is done to the end.
    """
    loop = runner.get_loop()
    task = loop.create_task(work)
    pressed = False

    def cancel(*_: object) -> None:
        nonlocal pressed
        if not pressed:
            pressed = True
            loop.call_soon_threadsafe(task.cancel)

    with _on_sigint(cancel):
        try:
            loop.run_until_complete(task)
        except asyncio.CancelledError:
            raise KeyboardInterrupt from None
        finally:
            if task.done() and not task.cancelled():
                task.exception()  # seen here; asyncio must not log it later


def _one_line(error: BaseException) -> str:
    return " ".join(str(error).split())


class _Chat:
    """The chat loop; it is the ``ChatContext`` of its commands."""

    def __init__(
        self,
        runner: asyncio.Runner,
        make_session: MakeSession,
        console: Console,
        trace: TraceWriter,
        read_line: Callable[[str], str],
        price: Price | None,
        history: History | None,
        notes: NoteCommands,
        commands: CommandRegistry,
    ) -> None:
        self.notes = notes
        self._commands = commands
        self._memory_lines = MemoryLines(console)
        self._runner = runner
        self._make_session = make_session
        self.console = console
        self.trace = trace
        self._read_line = read_line
        self.meter = Meter(console, trace, price, history)
        self._context: AbstractAsyncContextManager[ChatSession] | None = None
        self._session: ChatSession | None = None

    def run(self) -> None:
        self._open()
        while self._session is not None:  # None: a reset was interrupted
            try:
                line = self._read_line("> ").strip()
            except (EOFError, KeyboardInterrupt):
                line = "/exit"
            if line == "/exit":
                break
            try:
                self._handle(line)
            except KeyboardInterrupt:
                self.say("interrupted")
        if self._session is not None and (changes := self.changes()):
            self.say(f"{len(changes)} files were not applied")

    def close(self) -> None:
        """Close the session, if one is open, and say where its copy was left."""
        context, session = self._context, self._session
        if context is None or session is None:
            return
        self._context = self._session = None
        with _on_sigint(signal.SIG_IGN):
            try:
                self._runner.run(context.__aexit__(None, None, None))
            except Exception as error:  # noqa: BLE001 - one line, never a traceback
                self.say(f"the session did not close cleanly: {_one_line(error)}")
        if session.copy.root.exists():
            self.say(f"your copy is kept at {session.copy.root}")

    @property
    def session(self) -> ChatSession:
        assert self._session is not None  # commands run only while one is open
        return self._session

    def say(self, message: str) -> None:
        say(self.console, message)

    def ask(self, question: str) -> bool:
        try:
            answer = self._read_line(f"{MARK}{question} [y/N] ")
        except (EOFError, KeyboardInterrupt):
            return False
        return answer.strip().lower() in ("y", "yes")

    def changes(self) -> list[Change] | None:
        """What changed in the copy, or None if that cannot be told."""
        try:
            return find_changes(self.session.copy)
        except (WorkspaceError, OSError) as error:
            self.say(f"the changes cannot be found: {_one_line(error)}")
            return None

    def restart(self) -> None:
        self.close()
        self._open()

    def help_lines(self) -> list[str]:
        return [*self._commands.help_lines(), *_LAST_HELP]

    def _open(self) -> None:
        context = self._make_session()
        self.meter.new_chat()

        async def enter() -> None:
            # Kept here, inside the task: a Ctrl+C cannot come between the two.
            self._session = await context.__aenter__()
            self._context = context

        _cancellable(self._runner, enter())
        if self._session is not None:
            self._greet(self._session)

    def _greet(self, session: ChatSession) -> None:
        for name in session.copy.skipped:
            self.say(f"not copied: {name}")
        try:
            files, _ = walk(long_path(session.copy.base))
        except WorkspaceError as error:
            self.say(_one_line(error))
        else:
            if not files:
                self.say("warning: the copy holds no files")
        self.say("ready - /help lists the commands")

    def _handle(self, line: str) -> None:
        session = self._session
        if not line or session is None:
            return
        if not line.startswith("/"):
            self._turn(session, line)
        elif not self._commands.dispatch(self, line):
            self.say(f"unknown command: {line} - /help lists the commands")

    def _turn(self, session: ChatSession, message: str) -> None:
        self.meter.start()
        self._memory_lines.reset()  # a call left by an interrupted turn
        ended = "done"
        started = time.monotonic()
        try:
            self.trace.write("user", data={"text": message})
            _cancellable(self._runner, self._show(session, message))
        except KeyboardInterrupt:
            ended = "interrupted"
            self.say("interrupted")
            self.trace.write("interrupted")
        except SandboxError as error:  # a cancelled turn that could not freeze it
            ended = "interrupted"
            self.say(
                f"interrupted, but the sandbox was not paused: {_one_line(error)}"
                " - /reset starts a clean one"
            )
        except Exception as error:  # noqa: BLE001 - the chat must go on
            ended = "failed"
            name = type(error).__name__
            self.say(f"the turn failed: {name}: {_one_line(error)}")
        self.meter.report(time.monotonic() - started, ended)
        if changes := self.changes():
            self.say(f"{len(changes)} files changed - /diff, /apply")

    async def _show(self, session: ChatSession, message: str) -> None:
        async with aclosing(session.send(message)) as steps:
            async for step in steps:
                self.trace.write(step.kind, step.name, step.data)
                self.meter.note(step)
                if not self._memory_lines.show(step):
                    render_step(self.console, step)
                self.meter.estimate(step)
