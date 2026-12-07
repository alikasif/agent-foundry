"""``remember``, ``recall``, ``update`` and ``forget``: the agent's own notes.

They run on the host, against the memory of the chat's project and the global
one. They are not behind the plan gate.
"""

import asyncio
from collections.abc import Callable, Coroutine
from typing import Any

from harness.memory.store import MemoryStore, Note
from harness.memory.text import SIMILAR_AT, similarity

NOTE_CHARS = 300
MAX_KEYWORDS = 8
KEYWORD_CHARS = 30
QUERY_CHARS = 300
MAX_NOTES = 500  # per scope
MAX_RECALL = 10
MAX_ID = 2**63 - 1  # what SQLite can hold; a bigger number is no id
_SAVE_SCOPES = ("project", "global")
_FIND_SCOPES = ("all", "project", "global")
_UNAVAILABLE = "memory is not available right now; go on without it."

Tool = Callable[..., Coroutine[Any, Any, dict]]


def _line(text: str) -> str:
    """One line, with single spaces: how a note and a keyword are kept.

    A character that is no text (a lone surrogate, which JSON can carry) is
    replaced: the database could not take it.
    """
    return " ".join(text.split()).encode("utf-8", "replace").decode("utf-8")


def _checked_note(note: object) -> str | dict:
    """The note as it is kept, or the error result. ADK passes on what the model sent."""
    if not isinstance(note, str) or not (kept := _line(note)):
        return {"error": "note must be text: one fact worth keeping."}
    if len(kept) > NOTE_CHARS:
        return {
            "error": f"note is {len(kept)} characters; shorten it to "
            f"{NOTE_CHARS} or fewer, keeping the part that is useful later."
        }
    return kept


def _checked_keywords(keywords: object) -> list[str] | None | dict:
    """The keywords as they are kept (None: none given), or the error result."""
    if keywords is None:
        return None
    problem = {
        "error": f"keywords must be a list of at most {MAX_KEYWORDS} words or "
        f"short phrases of up to {KEYWORD_CHARS} characters each."
    }
    if not isinstance(keywords, list) or len(keywords) > MAX_KEYWORDS:
        return problem
    kept = []
    for keyword in keywords:
        if not isinstance(keyword, str) or not (word := _line(keyword)):
            return problem
        if len(word) > KEYWORD_CHARS:
            return problem
        kept.append(word)
    return kept


def _checked_id(note_id: object) -> int | dict:
    # A bool is an int to Python, but not an id.
    whole = isinstance(note_id, int) and not isinstance(note_id, bool)
    if whole and 1 <= note_id <= MAX_ID:
        return note_id
    return {"error": "id must be the whole number of a note, as recall shows it."}


def _checked_scope(scope: object, allowed: tuple[str, ...]) -> str | dict:
    if isinstance(scope, str) and scope in allowed:
        return scope
    return {"error": f"scope must be one of: {', '.join(allowed)}."}


def _shown(note: Note) -> dict:
    return {
        "id": note.id,
        "scope": note.scope,
        "text": note.text,
        "keywords": note.keywords,
    }


def make_memory_tools(
    store: MemoryStore, project: str, redact: Callable[[str], str]
) -> dict[str, Tool]:
    """The four tools of a chat on ``project``, by name.

    ``redact`` removes known secret values from every text before it is saved.
    """

    async def in_thread(function: Callable[..., Any], *arguments: Any) -> Any:
        # SQLite may wait for another chat's write: not on the event loop.
        return await asyncio.to_thread(function, *arguments)

    def _redacted(
        text: str, keywords: list[str] | None
    ) -> tuple[str, list[str] | None]:
        return redact(text), None if keywords is None else [redact(k) for k in keywords]

    # The inner functions' names and signatures are what the model is shown.
    async def remember(
        note: str, keywords: list[str] | None = None, scope: str = "project"
    ) -> dict:
        text = _checked_note(note)
        words = _checked_keywords(keywords)
        where = _checked_scope(scope, _SAVE_SCOPES)
        for checked in (text, words, where):
            if isinstance(checked, dict):
                return checked
        assert isinstance(text, str) and isinstance(where, str)
        assert not isinstance(words, dict)
        text, words = _redacted(text, words)
        try:
            alike = await in_thread(_most_similar, store, project, where, text)
            if alike is not None:
                return {
                    "similar": {
                        "id": alike.id,
                        "scope": alike.scope,
                        "text": alike.text,
                    },
                    "note": "Nothing saved: a very similar note exists. "
                    "Use update to change it.",
                }
            if await in_thread(store.count, project, where) >= MAX_NOTES:
                return {
                    "error": f"memory is full for scope {where} ({MAX_NOTES} notes): "
                    "make room with update (merge notes) or forget, then save again."
                }
            saved = await in_thread(store.add, project, where, text, words or [])
            # The text as kept (redacted, one line): what the user is shown.
            return {"id": saved, "text": text}
        except Exception:  # noqa: BLE001 - memory must never crash the turn
            return {"error": _UNAVAILABLE}

    async def recall(query: str, scope: str = "all", limit: int = 5) -> dict:
        if not isinstance(query, str) or not query.strip():
            return {"error": "query must be words that say what you want to know."}
        where = _checked_scope(scope, _FIND_SCOPES)
        if isinstance(where, dict):
            return where
        # A bool is an int to Python, but not a count of notes.
        if (
            not isinstance(limit, int)
            or isinstance(limit, bool)
            or not 1 <= limit <= MAX_RECALL
        ):
            return {"error": f"limit must be a whole number from 1 to {MAX_RECALL}."}
        try:
            found = await in_thread(
                lambda: store.search(
                    query[:QUERY_CHARS], project, limit=limit, scope=where
                )
            )
            await in_thread(store.touch, project, [note.id for note in found])
        except Exception:  # noqa: BLE001 - memory must never crash the turn
            return {"error": _UNAVAILABLE}
        return {"notes": [_shown(note) for note in found]}

    async def update(id: int, note: str, keywords: list[str] | None = None) -> dict:
        note_id = _checked_id(id)
        text = _checked_note(note)
        words = _checked_keywords(keywords)
        for checked in (note_id, text, words):
            if isinstance(checked, dict):
                return checked
        assert isinstance(note_id, int) and isinstance(text, str)
        assert not isinstance(words, dict)
        text, words = _redacted(text, words)
        try:
            changed = await in_thread(store.update, project, note_id, text, words)
        except Exception:  # noqa: BLE001 - memory must never crash the turn
            return {"error": _UNAVAILABLE}
        if not changed:
            return {"error": f"note {note_id} not found"}
        return {"id": note_id, "updated": True, "text": text}

    async def forget(id: int) -> dict:
        note_id = _checked_id(id)
        if isinstance(note_id, dict):
            return note_id
        try:
            gone = await in_thread(store.delete, project, note_id)
        except Exception:  # noqa: BLE001 - memory must never crash the turn
            return {"error": _UNAVAILABLE}
        if not gone:
            return {"error": f"note {note_id} not found"}
        return {"id": note_id, "forgotten": True}

    return {
        "remember": remember,
        "recall": recall,
        "update": update,
        "forget": forget,
    }


def _most_similar(
    store: MemoryStore, project: str, scope: str, text: str
) -> Note | None:
    """The note of ``scope`` that is at least ``SIMILAR_AT`` like ``text``, the likest.

    Only the scope the note is for: a global note neither blocks a project note
    nor is the one to rewrite for it.
    """
    best, best_score = None, 0.0
    for note in store.search(text, project, limit=10, scope=scope):
        score = similarity(text, note.text)
        if score >= SIMILAR_AT and score > best_score:
            best, best_score = note, score
    return best
