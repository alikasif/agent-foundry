import shutil
import sys
from collections.abc import Iterator
from contextlib import contextmanager, suppress
from pathlib import Path

from mini_harness.workspace.paths import Workspace

# The one place both loops can read: ReAct's file tools, and the container.
OUTPUTS = ".mini-harness/outputs"


class OutputsStartError(Exception):
    """Leftover outputs could not be cleared, so the program must not start."""


class OutputStore:
    """Saves long results as numbered files in the workspace, for the model to read.

    Numbering starts at 1 for each store, which lives as long as the program runs.
    """

    def __init__(self, workspace: Workspace) -> None:
        self._workspace = workspace
        self._count = 0

    def save(self, text: str) -> str:
        """Write `text` to the next file and return its path in the workspace.

        The text must be valid UTF-8 (no lone surrogates). Raises OSError when it
        cannot be saved: a full disk, no permission, a file already there, or a
        link on the way, which code in the container could have made. A link
        swapped in after that check on Linux can still get a file written outside
        the workspace (see README, "Long results").
        """
        # Counted before the attempt, so one planted file cannot block every save.
        self._count += 1
        path = f"{OUTPUTS}/{self._count}.txt"
        target = real_path(self._workspace, path)
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as file:  # x: never replace what is there
            file.write(text.encode("utf-8"))
        return path


@contextmanager
def saved_outputs(workspace: Workspace) -> Iterator[OutputStore]:
    """Yield a store. Outputs left by a crash are cleared first, all of them at exit.

    A failure to clear at start-up is an OutputsStartError. At exit it is only
    printed: raising there would hide the error that may be ending the program.
    """
    try:
        clear_outputs(workspace)
    except OSError as error:
        raise OutputsStartError(
            f"cannot clear {OUTPUTS} ({error}); remove it and start again"
        ) from error
    try:
        yield OutputStore(workspace)
    finally:
        try:
            clear_outputs(workspace)
        except OSError as error:
            print(f"mini-harness: could not remove {OUTPUTS}: {error}", file=sys.stderr)


def clear_outputs(workspace: Workspace) -> None:
    """Delete the outputs folder, then `.mini-harness` if that leaves it empty.

    Nothing else in `.mini-harness` is touched. Raises OSError, and removes nothing,
    if a link is on the way when checked. Links inside the outputs are removed, not
    followed. A link swapped in after the check on Linux can still get a file
    deleted outside the workspace (see README, "Long results").
    """
    outputs = real_path(workspace, OUTPUTS)
    with suppress(FileNotFoundError):
        shutil.rmtree(outputs)
    folder = outputs.parent
    if folder.is_dir() and not any(folder.iterdir()):
        folder.rmdir()


def real_path(workspace: Workspace, path: str) -> Path:
    """Where `path` is in the workspace. Raises OSError if a link is on the way.

    `resolve` follows links, and refuses ones that lead outside the workspace.
    One that leads to another place inside it would still redirect what is written
    or deleted, so the real location must be the path itself. This is a check, not
    a lock: the caller uses the path afterwards, and a link swapped in between can
    still be followed.
    """
    resolved = workspace.resolve(path)
    if resolved != workspace.root / path:
        raise OSError(f"{path} is not where it appears to be (a link?)")
    return resolved
