"""Runs inside the container, started as `python3 -c <this file>`.

It uses the standard library only and imports nothing from mini_harness, so it
works in any image that has Python. The host sends one JSON block per line and
gets one JSON line back for each: the output of the block and what went wrong.
"""

from __future__ import annotations

import io
import json
import os
import sys
import traceback
import types
from collections.abc import Callable
from contextlib import suppress
from pathlib import Path
from typing import Any, NamedTuple, NoReturn, TextIO

# Output of the code goes to files, not pipes, so that programs the code starts
# are captured too. /output is a small in-memory disk, which caps endless output.
OUTPUT_FILES = {1: Path("/output/stdout"), 2: Path("/output/stderr")}
WORKSPACE = "/workspace"
# characters sent back for each of stdout, stderr, exception and final
FIELD_LIMIT = 200_000
DRIVER_PID = os.getpid()

# The code runs in a real `__main__` module, as it would under plain Python.
# The code can still reach the link to the host, which is why the host trusts
# nothing it receives.
main_module = types.ModuleType("__main__")
sys.modules["__main__"] = main_module


class FinalCalled(BaseException):
    """Raised by FINAL. A BaseException, so `except Exception` does not catch it."""

    def __init__(self, text: str) -> None:
        super().__init__(text)
        self.text = text


class Outcome(NamedTuple):
    """What a block did besides print: how it failed, or what it called FINAL with."""

    exception: str | None = None
    final: str | None = None


def FINAL(answer: object = "") -> NoReturn:
    """Give `answer` as the answer to the user, and end the block."""
    # str() is called here, so that a value it fails on is an ordinary error.
    raise FinalCalled(str(answer))


main_module.__dict__["FINAL"] = FINAL


def main() -> None:
    """Tell the host we are ready, then run each block it sends."""
    link_in = os.fdopen(os.dup(0), encoding="utf-8")
    link_out = os.fdopen(os.dup(1), "w", encoding="utf-8")
    os.chdir(WORKSPACE)  # after the imports: see the --workdir of the host
    send(link_out, {"type": "ready"})
    redirect(0, os.devnull, os.O_RDONLY)  # input() in the code reaches end of file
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
    # New streams for each block, so what the code does to them ends with the block.
    # The code may put back `sys.__stdout__`, so that is the new stream too.
    stdout, stderr = (open_stream(fd) for fd in OUTPUT_FILES)
    sys.stdout = sys.__stdout__ = stdout
    sys.stderr = sys.__stderr__ = stderr
    outcome = run_code(request["language"], request["code"])
    flush(stdout, stderr)
    if os.getpid() != DRIVER_PID:
        os._exit(0)  # a child made by fork() must not go on serving the link
    return {
        "type": "done",
        "stdout": keep_ends(read_text(OUTPUT_FILES[1])),
        "stderr": keep_ends(read_text(OUTPUT_FILES[2])),
        "exception": keep_ends(outcome.exception) if outcome.exception else None,
        "final": None if outcome.final is None else keep_ends(outcome.final),
    }


def open_stream(fd: int) -> io.TextIOWrapper:
    """A text stream that writes to file descriptor `fd`, a line at a time.

    A character that cannot be encoded, such as a lone surrogate, is written as an
    escape instead of raising an error. There is no buffer below it, and a stream
    drops what it could not write, so nothing can reach a later block.
    """
    raw = io.FileIO(fd, "w", closefd=False)
    return io.TextIOWrapper(
        raw, encoding="utf-8", errors="backslashreplace", line_buffering=True
    )


def flush(*streams: io.TextIOWrapper) -> None:
    """Write out the last line of each stream, if it has no line end."""
    for stream in streams:
        # OSError: /output is full. ValueError: the code closed the stream.
        with suppress(OSError, ValueError):
            stream.flush()


def run_code(language: str, code: str) -> Outcome:
    """Run the code and say how it failed or what it called FINAL with."""
    runner = RUNNERS.get(language)
    if runner is None:
        available = ", ".join(RUNNERS)
        return Outcome(
            exception=f"unknown language {language!r}; the available ones are: "
            f"{available}"
        )
    return runner(code)


def run_python(code: str) -> Outcome:
    """Run Python code in the kept variables, as the `<code>` file."""
    try:
        # dont_inherit: this file's `from __future__` must not change the code.
        compiled = compile(code, "<code>", "exec", dont_inherit=True)
        exec(compiled, main_module.__dict__)  # noqa: S102
    except FinalCalled as called:
        return Outcome(final=called.text)
    except BaseException as error:  # noqa: BLE001 - even SystemExit
        # The first frame of the traceback is the exec line above. Skip it.
        frames = error.__traceback__.tb_next if error.__traceback__ else None
        return Outcome(
            exception="".join(traceback.format_exception(type(error), error, frames))
        )
    return Outcome()


RUNNERS: dict[str, Callable[[str], Outcome]] = {"python": run_python}


def redirect(fd: int, path: str | Path, flags: int) -> None:
    """Make file descriptor `fd` read or write the file at `path`."""
    handle = os.open(path, flags)
    os.dup2(handle, fd)
    os.close(handle)


def read_text(path: Path) -> str:
    """Read a file the code wrote, replacing bytes that are not UTF-8.

    The code may have deleted the file; then it wrote nothing anyone can read.
    """
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except FileNotFoundError:
        return ""


def keep_ends(text: str) -> str:
    """Keep the start and the end of long text and say how much was cut."""
    if len(text) <= FIELD_LIMIT:
        return text
    half = FIELD_LIMIT // 2
    cut = len(text) - 2 * half
    return f"{text[:half]}\n... [{cut:,} characters cut] ...\n{text[-half:]}"


if __name__ == "__main__":
    main()
