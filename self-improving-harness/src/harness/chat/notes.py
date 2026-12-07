"""``/memory`` and ``/forget N``: the user's own view of the notes.

They go to the store, not through the agent: a manual override in case the agent
saved something bad. The chat's event loop is idle between turns, so they may
call the store directly.
"""

from rich.console import Console

from harness.chat.render import say
from harness.memory.store import MemoryStore, MemoryStoreError, Note

LIST_LIMIT = 50
NOTE_CHARS = 300  # of a note on screen: all of it, as a note is at most that long
_MAX_ID = 2**63 - 1


def _short(text: str, limit: int) -> str:
    line = " ".join(text.split())
    return line if len(line) <= limit else line[: limit - 3] + "..."


def _listed(note: Note) -> str:
    uses = f"{note.uses} use{'' if note.uses == 1 else 's'}"
    return f"#{note.id} {note.scope}, {uses}: {_short(note.text, NOTE_CHARS)}"


class NoteCommands:
    """The commands of one chat, on the notes of its ``project``."""

    def __init__(
        self, console: Console, store: MemoryStore | None, project: str | None
    ) -> None:
        self._console = console
        self._store = store
        self._project = project or ""

    def _say(self, message: str) -> None:
        say(self._console, message)

    def memory(self, words: str) -> None:
        """List the notes, or those that match ``words``; each on one line."""
        if self._store is None:
            self._say("memory is not available")
            return
        try:
            if words:
                notes = self._store.search(words, self._project, limit=LIST_LIMIT)
            else:
                notes = self._store.list(self._project, LIST_LIMIT)
        except MemoryStoreError as error:
            self._say(" ".join(str(error).split()))
            return
        if not notes:
            self._say("no notes match" if words else "memory is empty")
        for note in notes:
            self._say(_listed(note))

    def forget(self, argument: str) -> None:
        """Delete the visible note numbered ``argument``, and say which it was."""
        if self._store is None:
            self._say("memory is not available")
            return
        if not argument.isascii() or not argument.isdigit():
            self._say("usage: /forget N - N is the number of a note, as /memory shows")
            return
        number = int(argument)
        try:
            note = self._store.get(self._project, number) if number <= _MAX_ID else None
            if note is None or not self._store.delete(self._project, number):
                self._say("no such note")
                return
        except MemoryStoreError as error:
            self._say(" ".join(str(error).split()))
            return
        self._say(f"forgot #{note.id} ({note.scope}): {_short(note.text, NOTE_CHARS)}")
