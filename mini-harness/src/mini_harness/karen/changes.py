import difflib
import os
import stat
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from mini_harness.workspace.paths import is_link

MAX_TEXT_CHARS = 200_000
MAX_TEXT_BYTES = 4 * MAX_TEXT_CHARS  # UTF-8 takes at most 4 bytes a character
# Folders that hold caches and saved outputs, not the user's work.
IGNORED_FOLDERS = frozenset(
    {
        ".mini-harness",
        "__pycache__",
        ".pytest_cache",
        ".ruff_cache",
        ".mypy_cache",
        ".venv",
        "node_modules",
    }
)
EMPTY_FILE = "(the file is empty)"
LINE_ENDINGS_ONLY = "(only the line endings or the end of the file changed)"


@dataclass(frozen=True)
class FileNote:
    size: int
    modified_ns: int
    text: str | None  # None when binary, unreadable or over 200,000 characters


Snapshot = dict[str, FileNote]


@dataclass(frozen=True)
class NotCopied:
    """The files that her copy of the workspace lacks, by path in the workspace."""

    names: tuple[str, ...] = ()  # the first ones
    more: int = 0  # how many more there were


ALL_COPIED = NotCopied()


@dataclass(frozen=True)
class Change:
    path: str
    kind: Literal["added", "changed", "deleted"]
    diff: str | None  # None when the text is not known


def take_snapshot(root: Path) -> Snapshot:
    """Note every file under `root` by its path, with forward slashes.

    Links and junctions are not followed, and files behind them are not noted.
    Caches and saved outputs are left out.
    """
    snapshot: Snapshot = {}
    for folder, folder_names, file_names in os.walk(root):
        # os.walk follows junctions on Windows, so they are dropped here.
        folder_names[:] = [
            name
            for name in folder_names
            if name not in IGNORED_FOLDERS and not is_link(Path(folder, name))
        ]
        for name in file_names:
            path = Path(folder, name)
            if note := note_file(path):
                snapshot[path.relative_to(root).as_posix()] = note
    return snapshot


def note_file(path: Path) -> FileNote | None:
    """The note for a regular file, or None for anything else or a file that is gone.

    Links, pipes and the like are skipped: reading one could leave the workspace
    or never end.
    """
    try:
        info = path.lstat()
    except OSError:  # it vanished since the folder was listed
        return None
    if not stat.S_ISREG(info.st_mode):
        return None
    return FileNote(info.st_size, info.st_mtime_ns, read_text(path, info.st_size))


def read_text(path: Path, size: int) -> str | None:
    """The text of the file, or None if it is binary, too long or cannot be read.

    A file that is too big is not opened. The read is also bounded, in case the
    file grew since its size was taken.
    """
    if size > MAX_TEXT_BYTES:
        return None
    try:
        with path.open("rb") as file:
            data = file.read(MAX_TEXT_BYTES + 1)
        text = data.decode("utf-8")
    except (OSError, UnicodeDecodeError):
        return None
    if len(text) > MAX_TEXT_CHARS or "\0" in text:
        return None
    return text


def find_changes(before: Snapshot, after: Snapshot) -> list[Change]:
    """The files added, changed or deleted between two snapshots, by path."""
    changes: list[Change] = []
    for path in sorted(before.keys() | after.keys()):
        old, new = before.get(path), after.get(path)
        if old and new and same(old, new):
            continue
        kind = "added" if old is None else "deleted" if new is None else "changed"
        changes.append(Change(path, kind, diff_of(old, new)))
    return changes


def same(old: FileNote, new: FileNote) -> bool:
    """Whether two notes are of the same file content.

    Text is compared by content. Where there is none, size and time stand in, so
    a big or binary file is not read.
    """
    if old.text is not None and new.text is not None:
        return old.text == new.text
    if old.text is None and new.text is None:
        return (old.size, old.modified_ns) == (new.size, new.modified_ns)
    return False


def diff_of(old: FileNote | None, new: FileNote | None) -> str | None:
    """A unified diff of the two texts, or None if either text is not known.

    A missing note (the file was added or deleted) counts as an empty text.
    """
    old_text = "" if old is None else old.text
    new_text = "" if new is None else new.text
    if old_text is None or new_text is None:
        return None
    lines = difflib.unified_diff(
        old_text.splitlines(), new_text.splitlines(), "before", "after", lineterm=""
    )
    if diff := "\n".join(lines):
        return diff
    return EMPTY_FILE if old is None or new is None else LINE_ENDINGS_ONLY
