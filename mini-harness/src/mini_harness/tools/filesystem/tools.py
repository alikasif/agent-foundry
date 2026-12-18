import io
import os
from typing import Annotated

from langchain_core.tools import BaseTool, tool
from pydantic import Field

from mini_harness.tools.errors import ToolError, file_errors, refuse_folder
from mini_harness.workspace.paths import Workspace

# The most a part of a file may hold, note included. It is the limit the agent
# puts on every result, so a part is never saved again.
PART_LIMIT = 20_000
# What a part's lines may hold: the rest is kept free for the note at its end.
LINES_ROOM = PART_LIMIT - 200


def filesystem_tools(workspace: Workspace) -> list[BaseTool]:
    @tool
    def read_file(
        path: str,
        start_line: Annotated[int, Field(ge=1)] = 1,
        max_lines: Annotated[int, Field(ge=1)] | None = None,
    ) -> str:
        """Read a text file. The path is relative to the workspace.

        A file too big to return whole comes back in parts of whole lines. The end
        of each part tells you the start_line of the next. To read a part you
        choose, give start_line (the first line is 1) and max_lines.
        """
        with file_errors(path):
            target = workspace.resolve(path)
            refuse_folder(target, path)
            text = target.read_text(encoding="utf-8")
        return read_part(text, start_line, max_lines)

    @tool
    def write_file(path: str, content: str) -> str:
        """Create a file, or replace it completely. Missing folders are created.

        The path is relative to the workspace. To change part of an existing file,
        use edit_file instead.
        """
        text = content.replace("\r\n", "\n")
        with file_errors(path):
            # Encode before touching the file, so text that can't be encoded fails
            # while the old file is still intact.
            data = text.encode("utf-8")
            # resolve checks the path, then it is used again: a link swapped in
            # between can still be followed on Linux (README, "Long results").
            target = workspace.resolve(path)
            refuse_folder(target, path)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        return f"Wrote {len(text.splitlines())} lines to {path}"

    @tool
    def list_files(path: str = ".") -> str:
        """List the files in a folder, one per line; folders end in /.

        The path is relative to the workspace.
        """
        with file_errors(path):
            target = workspace.resolve(path)
            # Not following links: a Linux symlink made in the container cannot
            # be followed on Windows, and failing on it would hide the whole folder.
            with os.scandir(target) as entries:
                names = [
                    entry.name + ("/" if entry.is_dir(follow_symlinks=False) else "")
                    for entry in entries
                ]
        return "\n".join(sorted(names)) or "(empty folder)"

    return [read_file, write_file, list_files]


def read_part(text: str, start_line: int, max_lines: int | None) -> str:
    """Whole lines of `text` from `start_line`, at most `max_lines`, within the limit.

    A part that stops before the end of the text ends in a note with the start_line
    of the next part. A line too long to show is cut by characters.
    """
    if start_line == 1 and max_lines is None and len(text) <= PART_LIMIT:
        return text
    # read_file has already turned a lone "\r" into "\n", so it ends a line here
    # (bash does not count it). Other separators, like "\x0c", do not.
    lines = io.StringIO(text).readlines() or [""]  # an empty file has one empty line
    total = len(lines)
    if start_line > total:
        raise ToolError(
            f"start_line {start_line:,} is past the end; the file has {total:,} lines"
        )
    first = start_line - 1
    last = total if max_lines is None else min(total, first + max_lines)
    end, size = first, 0
    while end < last and size + len(lines[end]) <= LINES_ROOM:
        size += len(lines[end])
        end += 1
    if end == first:
        return cut_line(lines[first].rstrip("\n"), start_line, total)
    part = "".join(lines[first:end])
    if end == total:
        return part
    shown = f"lines {start_line:,} to {end:,} of {total:,}"
    return f"{part}[{shown}; go on with start_line={end + 1}]"


def cut_line(line: str, number: int, total: int) -> str:
    """The start of a line too long to show, and a note that points to bash."""
    note = (
        f"line {number:,} has {len(line):,} characters, "
        f"so only the first {LINES_ROOM:,} are shown; use bash to see the rest"
    )
    if number < total:
        note += f"; go on with start_line={number + 1}"
    return f"{line[:LINES_ROOM]}\n[{note}]"
