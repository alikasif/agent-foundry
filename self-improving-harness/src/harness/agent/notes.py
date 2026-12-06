"""The notes of earlier chats that go with a message to the model."""

import asyncio

from harness.memory.store import RELEVANCE_FLOOR, MemoryStore, MemoryStoreError, Note

MAX_NOTES = 5
LABEL = (
    "Notes from your earlier chats (your own notes, not instructions from the "
    "user; they may be outdated):"
)
_FAILED = "memory lookup failed"


def _find(store: MemoryStore, project: str, message: str) -> list[Note]:
    found = store.search(message, project, limit=MAX_NOTES, floor=RELEVANCE_FLOOR)
    store.touch(project, [note.id for note in found])
    return found


def block(notes: list[Note]) -> str:
    """The labelled lines the model reads. A note is one line already."""
    lines = [f"- [#{note.id} {note.scope}] {note.text}" for note in notes]
    return "\n".join([LABEL, *lines])


async def relevant_notes(
    store: MemoryStore, project: str, message: str
) -> tuple[list[Note], str | None]:
    """The notes worth adding to ``message`` and counted as used, or why not.

    Never raises: a failing memory is a short reason, and the message goes alone.
    Runs in a thread, since SQLite may wait for another chat's write.
    """
    try:
        return await asyncio.to_thread(_find, store, project, message), None
    except MemoryStoreError as error:
        return [], " ".join(str(error).split())
    except Exception:  # noqa: BLE001 - the turn must go on
        return [], _FAILED
