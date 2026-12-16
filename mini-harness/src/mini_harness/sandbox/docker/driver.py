"""Runs inside the container, started as `python3 -c <this file>`.

It uses the standard library only and imports nothing from mini_harness, so it
works in any image that has Python. The host sends one JSON block per line and
gets one JSON line back for each: the output of the block and what went wrong.
"""

from __future__ import annotations

import json
import os
import sys
import traceback
from collections.abc import Callable
from pathlib import Path
from typing import Any, TextIO

# Output of the code goes to files, not pipes, so that programs the code starts
# are captured too. /output is a small in-memory disk, which caps endless output.
OUTPUT_FILES = {1: Path("/output/stdout"), 2: Path("/output/stderr")}
FIELD_LIMIT = 200_000  # characters sent back for each of stdout, stderr, exception

# The variables of the code. They are not this file's own, so the code cannot
# reach the link to the host.
namespace: dict[str, Any] = {"__name__": "__main__"}


def main() -> None:
    """Tell the host we are ready, then run each block it sends."""
    link_in = os.fdopen(os.dup(0), encoding="utf-8")
    link_out = os.fdopen(os.dup(1), "w", encoding="utf-8")
    send(link_out, {"type": "ready"})
    redirect(0, os.devnull, os.O_RDONLY)  # input() in the code reaches end of file
    park_output()
    for line in link_in:
        send(link_out, run_request(json.loads(line)))


def send(link: TextIO, message: dict[str, Any]) -> None:
    """Send one message to the host."""
    link.write(json.dumps(message) + "\n")
    link.flush()


def run_request(request: dict[str, str]) -> dict[str, Any]:
    """Run one block and describe what it did."""
    for fd, path in OUTPUT_FILES.items():
        redirect(fd, path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_APPEND)
    problems = [run_code(request["language"], request["code"]), finish_output()]
    exception = "\n".join(problem for problem in problems if problem)
    return {
        "type": "done",
        "stdout": keep_ends(read_text(OUTPUT_FILES[1])),
        "stderr": keep_ends(read_text(OUTPUT_FILES[2])),
        "exception": keep_ends(exception) if exception else None,
    }


def run_code(language: str, code: str) -> str | None:
    """Run the code. Return the traceback if it failed, else None."""
    runner = RUNNERS.get(language)
    if runner is None:
        available = ", ".join(RUNNERS)
        return f"unknown language {language!r}; the available ones are: {available}"
    return runner(code)


def run_python(code: str) -> str | None:
    """Run Python code in the kept variables, as the `<code>` file."""
    try:
        exec(compile(code, "<code>", "exec"), namespace)  # noqa: S102
    except BaseException as error:  # noqa: BLE001 - the code can raise anything
        # The first frame of the traceback is the exec line above. Skip it.
        frames = error.__traceback__.tb_next if error.__traceback__ else None
        return "".join(traceback.format_exception(type(error), error, frames))
    return None


RUNNERS: dict[str, Callable[[str], str | None]] = {"python": run_python}


def finish_output() -> str | None:
    """Write out what the code printed, then stop writing to the files.

    Returns a note when some output could not be written because /output is full.
    The text that did not fit stays in Python's buffer. Flushing a second time,
    with the output pointed at /dev/null, throws it away, so it cannot appear in
    the output of the next block.
    """
    note = None
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.flush()
        except OSError as error:
            note = f"some output was lost: {error}"
    park_output()
    for stream in (sys.stdout, sys.stderr):
        stream.flush()
    return note


def park_output() -> None:
    """Send anything printed between blocks to /dev/null."""
    for fd in OUTPUT_FILES:
        redirect(fd, os.devnull, os.O_WRONLY)


def redirect(fd: int, path: str | Path, flags: int) -> None:
    """Make file descriptor `fd` read or write the file at `path`."""
    handle = os.open(path, flags)
    os.dup2(handle, fd)
    os.close(handle)


def read_text(path: Path) -> str:
    """Read a file the code wrote, replacing bytes that are not UTF-8."""
    return path.read_text(encoding="utf-8", errors="replace")


def keep_ends(text: str) -> str:
    """Keep the start and the end of long text and say how much was cut."""
    if len(text) <= FIELD_LIMIT:
        return text
    half = FIELD_LIMIT // 2
    cut = len(text) - 2 * half
    return f"{text[:half]}\n... [{cut:,} characters cut] ...\n{text[-half:]}"


if __name__ == "__main__":
    main()
