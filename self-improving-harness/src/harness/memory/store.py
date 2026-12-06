"""The notes, in one SQLite file with full-text search. Standard library only.

A chat sees the notes of its own project and the global ones, and never another
project's: every method takes the chat's project key and applies that rule.
"""

import sqlite3
import threading
import time
from collections import Counter
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path

from harness.memory.text import search_terms, terms

SCHEMA_VERSION = 1
BUSY_S = 5.0
NOTE_SEPARATOR = "\n"  # between the keywords of one note, in the one column

# The lowest score (the sign-flipped FTS5 bm25 rank) of the best note for a message
# that is worth adding to it. Found with tests/memory/test_calibration.py: 18
# realistic notes (4 of this project, 4 of another, 10 global) against messages as
# one would type them to a coding agent. Scores of the best note per message:
#   12 relevant messages (a note is about the task):          2.52 to 8.55
#   8 unrelated messages (no word shared with any note):      none (0)
#   5 weak ones (only a common word shared: "run", "user"):   0.87 to 1.62
# Floor 2.0 lies in the gap between 1.62 and 2.52. A lone word of a note's text that
# many notes use scores low; a keyword, a rare word or several words score high.
# Not separable by score: a rare word shared by chance ("a good code of conduct"
# finds a note on code style, 4.09). That is the price of keyword search; the notes
# are labelled as possibly outdated, and the keywords an agent writes sharpen it.
RELEVANCE_FLOOR = 2.0
# Scores grow with the number of notes in the whole file (bm25's idf, whatever the
# project), and are about 0 for a memory of 1 or 2 notes (0.000004 for a keyword
# hit), 1.8 for 3 notes and 3.0 for 4: a floor would hide every note of a young
# memory, which is the chat after the first. With the first 12 of the notes above:
# relevant 2.39 to 7.18, weak up to 1.58, so the floor works; with the first 10:
# relevant from 2.04, weak up to 2.04, so it does not. Below 12 notes in the file,
# the floor is not applied; at most 5 notes of 300 characters are the price.
FLOOR_FROM_NOTES = 12
# A fixed floor still lets one shared mid-frequency word through once the file is big
# (bm25's idf grows: "server" in 7% of the notes scored 2.0 at 31 notes, 2.5 at 300
# and put 5 unrelated notes into a message). So `relevant`, the search for
# automatic injection, also needs 2 distinct matched query terms when the query has
# 2 or more (a keyword counts as a matched term), and keeps only the notes whose
# score is at least KEEP_FRACTION of the best one's. See test_relevant.py.
KEEP_FRACTION = 0.5
CANDIDATES = 30  # looked at before those rules

_COLUMNS = "n.id, n.scope, n.text, n.keywords, n.created, n.last_used, n.uses"
_SCHEMA = (
    """CREATE TABLE notes (
        id INTEGER PRIMARY KEY,
        scope TEXT NOT NULL,
        text TEXT NOT NULL,
        keywords TEXT NOT NULL,
        created REAL NOT NULL,
        last_used REAL NOT NULL,
        uses INTEGER NOT NULL DEFAULT 0
    )""",
    "CREATE INDEX notes_scope ON notes (scope)",
    """CREATE VIRTUAL TABLE notes_fts USING fts5(
        text, keywords, content='notes', content_rowid='id',
        tokenize='porter unicode61'
    )""",
    """CREATE TRIGGER notes_added AFTER INSERT ON notes BEGIN
        INSERT INTO notes_fts(rowid, text, keywords)
        VALUES (new.id, new.text, new.keywords);
    END""",
    """CREATE TRIGGER notes_removed AFTER DELETE ON notes BEGIN
        INSERT INTO notes_fts(notes_fts, rowid, text, keywords)
        VALUES ('delete', old.id, old.text, old.keywords);
    END""",
    # Only a change of the searched columns: touching a note leaves the index be.
    """CREATE TRIGGER notes_changed AFTER UPDATE OF text, keywords ON notes BEGIN
        INSERT INTO notes_fts(notes_fts, rowid, text, keywords)
        VALUES ('delete', old.id, old.text, old.keywords);
        INSERT INTO notes_fts(rowid, text, keywords)
        VALUES (new.id, new.text, new.keywords);
    END""",
)


class MemoryStoreError(Exception):
    """The memory cannot be used. The text is one line, for the user."""


@dataclass(frozen=True)
class Note:
    """One note. ``scope`` is "project" (this chat's) or "global"."""

    id: int
    scope: str
    text: str
    keywords: list[str]
    created: float
    last_used: float
    uses: int
    score: float = 0.0  # from a search: higher is more relevant


def _stored_scopes(project: str, scope: str) -> list[str]:
    """The values of the ``scope`` column a chat may reach with ``scope``."""
    if scope == "project":
        return [f"project:{project}"]
    if scope == "global":
        return ["global"]
    if scope == "all":
        return [f"project:{project}", "global"]
    raise ValueError(f"unknown scope {scope!r}")


def _note(row: tuple, score: float = 0.0) -> Note:
    id_, scope, text, keywords, created, last_used, uses = row
    return Note(
        id_,
        "global" if scope == "global" else "project",
        text,
        [word for word in keywords.split(NOTE_SEPARATOR) if word],
        created,
        last_used,
        uses,
        score,
    )


def _failed(error: sqlite3.Error) -> MemoryStoreError:
    # The text of SQLite, in lower case; no statement is ever part of it.
    reason = " ".join(str(error).split()).lower()
    return MemoryStoreError(f"memory is unavailable: the database failed ({reason})")


class MemoryStore:
    """The notes of every project, in the file at ``path``.

    Safe to share between threads: one connection, one lock. Raises
    ``MemoryStoreError`` if the file cannot be used, now or later.
    """

    def __init__(self, path: Path, clock: Callable[[], float] = time.time) -> None:
        self._clock = clock
        self._lock = threading.Lock()
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            self._db = sqlite3.connect(
                path, timeout=BUSY_S, check_same_thread=False, isolation_level=None
            )
        except OSError as error:
            raise MemoryStoreError(f"memory is unavailable: {error.strerror}") from None
        except sqlite3.Error as error:
            raise MemoryStoreError(
                f"memory is unavailable: the database could not be opened ({error})"
            ) from None
        try:
            self._prepare()
        except BaseException:
            self._db.close()
            raise

    def _prepare(self) -> None:
        """Check the version, then make the schema on a new file."""
        try:
            version = self._db.execute("PRAGMA user_version").fetchone()[0]
            others = self._db.execute("SELECT count(*) FROM sqlite_master").fetchone()[
                0
            ]
            # Not even the journal mode of a file that is not ours is changed.
            if version not in (0, SCHEMA_VERSION):
                raise MemoryStoreError(
                    f"memory is unavailable: the database has schema version "
                    f"{version}, not {SCHEMA_VERSION}; it was left alone"
                )
            if version == 0 and others:
                raise MemoryStoreError(
                    "memory is unavailable: the file is a database of something "
                    "else; it was left alone"
                )
            self._db.execute("PRAGMA journal_mode = WAL").fetchall()
            self._db.execute("PRAGMA synchronous = NORMAL")
            if version == 0:
                self._create()
        except sqlite3.Error as error:
            raise _failed(error) from None

    def _create(self) -> None:
        # Two chats may start on a new file together: the loser finds it made.
        self._db.execute("BEGIN IMMEDIATE")
        try:
            version = self._db.execute("PRAGMA user_version").fetchone()[0]
            if version == 0:
                for statement in _SCHEMA:
                    self._db.execute(statement)
                self._db.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
            self._db.execute("COMMIT")
        except BaseException:
            self._db.execute("ROLLBACK")
            raise

    def close(self) -> None:
        with self._lock:
            self._db.close()

    def add(self, project: str, scope: str, text: str, keywords: list[str]) -> int:
        """Save a note, in this project's scope or the global one; its id."""
        (stored,) = _stored_scopes(project, scope)
        now = self._clock()
        row = (stored, text, NOTE_SEPARATOR.join(keywords), now, now)
        cursor = self._write(
            "INSERT INTO notes (scope, text, keywords, created, last_used) "
            "VALUES (?, ?, ?, ?, ?)",
            row,
        )
        if cursor.lastrowid is None:
            raise MemoryStoreError("memory is unavailable: the note was not saved")
        return cursor.lastrowid

    def get(self, project: str, note_id: int) -> Note | None:
        rows = self._read(
            f"SELECT {_COLUMNS} FROM notes n WHERE n.id = ? AND {_in(2)}",
            (note_id, *_stored_scopes(project, "all")),
        )
        return _note(rows[0]) if rows else None

    def update(
        self, project: str, note_id: int, text: str, keywords: list[str] | None
    ) -> bool:
        """Change a visible note; the keywords stay if None. False if not found."""
        scopes = _stored_scopes(project, "all")
        if keywords is None:
            sql = f"UPDATE notes AS n SET text = ? WHERE n.id = ? AND {_in(2)}"
            values: tuple = (text, note_id, *scopes)
        else:
            sql = (
                "UPDATE notes AS n SET text = ?, keywords = ? "
                f"WHERE n.id = ? AND {_in(2)}"
            )
            values = (text, NOTE_SEPARATOR.join(keywords), note_id, *scopes)
        return self._write(sql, values).rowcount > 0

    def delete(self, project: str, note_id: int) -> bool:
        """Remove a visible note. False if it was not found."""
        sql = f"DELETE FROM notes AS n WHERE n.id = ? AND {_in(2)}"
        values = (note_id, *_stored_scopes(project, "all"))
        return self._write(sql, values).rowcount > 0

    def search(
        self,
        text: str,
        project: str,
        limit: int = 5,
        floor: float = 0.0,
        scope: str = "all",
    ) -> list[Note]:
        """The notes that match the words of ``text``, best first.

        Only those with a score of at least ``floor`` (not applied while the file
        holds fewer than ``FLOOR_FROM_NOTES`` notes: scores say nothing there);
        none for text without words. A search does not count as a use: see
        ``touch``.
        """
        query = search_terms(text)
        if not query:
            return []
        if floor > 0 and self._read("SELECT count(*) FROM notes", ())[0][0] < (
            FLOOR_FROM_NOTES
        ):
            floor = 0.0
        scopes = _stored_scopes(project, scope)
        rows = self._read(
            f"SELECT {_COLUMNS}, -bm25(notes_fts, 1.0, 3.0) AS score "
            "FROM notes_fts JOIN notes n ON n.id = notes_fts.rowid "
            f"WHERE notes_fts MATCH ? AND {_in(len(scopes))} "
            "ORDER BY score DESC, n.last_used DESC, n.id LIMIT ?",
            (query, *scopes, limit),
        )
        return [_note(row[:7], row[7]) for row in rows if row[7] >= floor]

    def relevant(self, text: str, project: str, limit: int = 5) -> list[Note]:
        """The notes to add to the message ``text`` on their own, best first.

        Above the floor (see ``search``), matching 2 distinct query terms if the
        query has 2 or more, and within ``KEEP_FRACTION`` of the best score.
        """
        found = self.search(text, project, limit=CANDIDATES, floor=RELEVANCE_FLOOR)
        if len(terms(text)) >= 2 and found:
            hits = self._matched(terms(text), [note.id for note in found])
            found = [note for note in found if hits[note.id] >= 2]
        if found:
            cut = found[0].score * KEEP_FRACTION
            found = [note for note in found if note.score >= cut]
        return found[:limit]

    def _matched(self, words: list[str], ids: list[int]) -> Counter[int]:
        """For each note of ``ids``, how many of ``words`` it holds, as the index
        sees them (stemmed; text and keywords)."""
        counts: Counter[int] = Counter()
        marks = ", ".join("?" * len(ids))
        for word in words:
            rows = self._read(
                "SELECT rowid FROM notes_fts "
                f"WHERE notes_fts MATCH ? AND rowid IN ({marks})",
                (f'"{word}"', *ids),
            )
            counts.update(row[0] for row in rows)
        return counts

    def count(self, project: str, scope: str) -> int:
        """How many notes are in "project" (this one's) or "global"."""
        (stored,) = _stored_scopes(project, scope)
        rows = self._read("SELECT count(*) FROM notes n WHERE n.scope = ?", (stored,))
        return rows[0][0]

    def touch(self, project: str, note_ids: Iterable[int]) -> None:
        """Count a use of each visible note: an injection or a ``recall``."""
        ids = list(note_ids)
        if not ids:
            return
        scopes = _stored_scopes(project, "all")
        self._write(
            "UPDATE notes AS n SET last_used = ?, uses = uses + 1 "
            f"WHERE n.id IN ({', '.join('?' * len(ids))}) AND {_in(len(scopes))}",
            (self._clock(), *ids, *scopes),
        )

    def _read(self, sql: str, values: tuple) -> list[tuple]:
        with self._lock:
            try:
                return self._db.execute(sql, values).fetchall()
            except sqlite3.Error as error:
                raise _failed(error) from None

    def _write(self, sql: str, values: tuple) -> sqlite3.Cursor:
        with self._lock:
            try:
                return self._db.execute(sql, values)
            except sqlite3.Error as error:
                raise _failed(error) from None

    # Last: the name hides the builtin ``list`` for annotations that follow it.
    def list(self, project: str, limit: int, scope: str = "all") -> list[Note]:
        """The visible notes, most recently used first."""
        scopes = _stored_scopes(project, scope)
        rows = self._read(
            f"SELECT {_COLUMNS} FROM notes n WHERE {_in(len(scopes))} "
            "ORDER BY n.last_used DESC, n.id DESC LIMIT ?",
            (*scopes, limit),
        )
        return [_note(row) for row in rows]


def _in(count: int) -> str:
    """``n.scope IN (?, ...)`` for ``count`` scopes."""
    return f"n.scope IN ({', '.join('?' * count)})"
