"""Runs inside the container, started as `python3 -c <this file>`.

It uses the standard library only and imports nothing from mini_harness, so it
works in any image that has Python. The host sends one JSON block per line and
gets one JSON line back for each: the output of the block and what went wrong.
While a block runs, the code may ask the host to search the web: the driver sends a
search request and waits for the reply, which is the next line from the host.
"""

from __future__ import annotations

import io
import json
import os
import re
import signal
import subprocess
import sys
import threading
import traceback
import types
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from contextlib import suppress
from pathlib import Path
from typing import Any, NamedTuple, NoReturn, TextIO

# Output of the code goes to files, not pipes, so that programs the code starts
# are captured too. /output is a small in-memory disk, which caps endless output.
OUTPUT_FILES = {1: Path("/output/stdout"), 2: Path("/output/stderr")}
WORKSPACE = "/workspace"
# The first line of awk code may name the file for awk to read.
INPUT_LINE = re.compile(r"# input: *(\S.*)")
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


class SearchError(Exception):
    """Raised by web_search when the search failed or cannot be made."""


class Outcome(NamedTuple):
    """What a block did besides print: how it failed, or what it called FINAL with."""

    exception: str | None = None
    final: str | None = None


def FINAL(answer: object = "") -> NoReturn:
    """Give `answer` as the answer to the user, and end the block."""
    # str() is called here, so that a value it fails on is an ordinary error.
    raise FinalCalled(str(answer))


class HostLink:
    """The driver's end of the link to the host, one JSON message per line.

    The lock is held from a search request until its reply. So threads cannot take
    each other's replies, and nothing but the search that is waiting for a reply
    reads the link while a block runs. Between blocks the main loop reads it, and
    `block_running` is False, so a thread left over from an earlier block cannot.
    """

    def __init__(self, reader: TextIO, writer: TextIO) -> None:
        self.reader = reader
        self.writer = writer
        self.lock = threading.Lock()
        self.block_running = False

    def send(self, message: dict[str, Any]) -> None:
        """Send one message to the host."""
        self.writer.write(json.dumps(message) + "\n")
        self.writer.flush()

    def search(self, query: str, max_results: int) -> list[dict[str, str]]:
        """Ask the host to search, and wait for its reply.

        The exchange runs in a thread of its own, which is waited for. A signal
        handler that raises, such as one for signal.alarm, interrupts the wait, but
        leaving the `with` still waits for the exchange. So the code gets control
        back only when the reply has come. The exchange keeps the lock until then,
        so the reply cannot be taken for the reply to the next search.
        """
        with ThreadPoolExecutor(max_workers=1) as exchange:
            reply = exchange.submit(self._exchange, query, max_results).result()
        if reply["error"] is not None:
            raise SearchError(reply["error"])
        return reply["results"]

    def _exchange(self, query: str, max_results: int) -> dict[str, Any]:
        with self.lock:
            if not self.block_running:
                raise SearchError("web_search works only while a block is running")
            self.send({"type": "search", "query": query, "max_results": max_results})
            return json.loads(self.reader.readline())

    def end_block(self) -> None:
        """Stop searches from now on. A search under way is finished first."""
        self.block_running = False  # at once, so searches still waiting are refused
        with self.lock:
            pass


# Private copies of stdin and stdout are the link, as the code's own are redirected.
host = HostLink(
    os.fdopen(os.dup(0), encoding="utf-8"), os.fdopen(os.dup(1), "w", encoding="utf-8")
)


def web_search(query: str, max_results: int = 5) -> list[dict[str, str]]:
    """Search the web: a list of {"title", "url", "content"}, one for each result.

    `max_results` is from 1 to 10. Raises SearchError if the search fails, and also
    in another process, such as a Pool worker, which cannot use the link.
    """
    if not isinstance(query, str):
        raise TypeError(f"query must be a str, not {type(query).__name__}")
    if isinstance(max_results, bool) or not isinstance(max_results, int):
        raise TypeError(f"max_results must be an int, not {type(max_results).__name__}")
    if os.getpid() != DRIVER_PID:
        raise SearchError("web_search works from threads, not from other processes")
    return host.search(query, max_results)


main_module.__dict__.update(FINAL=FINAL, web_search=web_search, SearchError=SearchError)


def main() -> None:
    """Tell the host we are ready, then run each block it sends."""
    os.chdir(WORKSPACE)  # after the imports: see the --workdir of the host
    host.send({"type": "ready"})
    redirect(0, os.devnull, os.O_RDONLY)  # input() in the code reaches end of file
    for line in host.reader:
        host.send(run_request(json.loads(line)))


def run_request(request: dict[str, Any]) -> dict[str, Any]:
    """Run one block and describe what it did."""
    for fd, path in OUTPUT_FILES.items():
        redirect(fd, path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_APPEND)
    # New streams for each block, so what the code does to them ends with the block.
    # The code may put back `sys.__stdout__`, so that is the new stream too.
    stdout, stderr = (open_stream(fd) for fd in OUTPUT_FILES)
    sys.stdout = sys.__stdout__ = stdout
    sys.stderr = sys.__stderr__ = stderr
    host.block_running = True
    outcome = run_code(request["language"], request["code"], request["timeout"])
    flush(stdout, stderr)
    if os.getpid() != DRIVER_PID:
        os._exit(0)  # a child made by fork() must not go on serving the link
    host.end_block()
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


def run_code(language: str, code: str, timeout: int) -> Outcome:
    """Run the code and say how it failed or what it called FINAL with."""
    runner = RUNNERS.get(language)
    if runner is None:
        available = ", ".join(RUNNERS)
        return Outcome(
            exception=f"unknown language {language!r}; the available ones are: "
            f"{available}"
        )
    try:
        return runner(code, timeout)
    except OSError as error:  # bash or awk: no room for the script, or no program
        return Outcome(exception=f"the code could not be run: {error}")


def run_python(code: str, timeout: int) -> Outcome:
    """Run Python code in the kept variables, as the `<code>` file.

    The host keeps the time limit, as the code can't be stopped from in here.
    """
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


def run_bash(code: str, timeout: int) -> Outcome:
    """Run bash code in a new process, so only files are kept between blocks."""
    return run_program(["bash", write_script("bash", code)], timeout)


def run_awk(code: str, timeout: int) -> Outcome:
    """Run awk code on the file named in its first line, if that line names one."""
    command = ["awk", "-f", write_script("awk", code)]
    if named := INPUT_LINE.match(code):
        # "./": awk takes a name like "a=b" for a variable, and "-v" for an option.
        command.append(os.path.join(".", named[1].strip()))
    return run_program(command, timeout)


def write_script(language: str, code: str) -> str:
    """Save code to a file, as one argument is limited to 128 KB on Linux.

    The file is in /output, away from the captured output: a name of its own.
    """
    path = Path(f"/output/code.{language}")
    # errors: a lone surrogate in the code is a replaced character, not a crash
    path.write_text(code, encoding="utf-8", errors="replace")
    return str(path)


def run_program(command: list[str], timeout: int) -> Outcome:
    """Run a program for up to `timeout` seconds, and stop what it left running.

    Its output already goes to the files, so only the program itself is waited for.
    It leads a session of its own, so everything it started, such as background
    jobs, is stopped with it, also when it ended on its own.
    """
    program = subprocess.Popen(
        command, stdin=subprocess.DEVNULL, start_new_session=True, cwd=WORKSPACE
    )
    try:
        exit_code = program.wait(timeout)
        outcome = Outcome(exception=f"exit code {exit_code}" if exit_code else None)
    except subprocess.TimeoutExpired:
        outcome = Outcome(exception=f"timed out after {timeout}s")
    kill_session(program.pid)
    program.wait()  # reap the program, if it had to be killed
    return outcome


def kill_session(session_id: int) -> None:
    """Kill every process of the session, the leader included.

    The leader's process group goes first, in one stroke, as a program that keeps
    forking could outrun the scan. The scan finds the rest: `timeout` and `set -m`
    start groups of their own, which stay in the session. A program that calls
    setsid leaves it, and can outlive the block.

    Linux only, as this file runs in the container, so pyrefly, which checks it
    as the host's system, is told to let these through.
    """
    with suppress(OSError):  # the group has ended
        os.killpg(session_id, signal.SIGKILL)  # pyrefly: ignore[missing-attribute]
    for pid in filter(str.isdigit, os.listdir("/proc")):
        with suppress(OSError):  # the process has ended
            if os.getsid(int(pid)) == session_id:  # pyrefly: ignore[missing-attribute]
                os.kill(int(pid), signal.SIGKILL)  # pyrefly: ignore[missing-attribute]


RUNNERS: dict[str, Callable[[str, int], Outcome]] = {
    "python": run_python,
    "bash": run_bash,
    "awk": run_awk,
}


def redirect(fd: int, path: str | Path, flags: int) -> None:
    """Make file descriptor `fd` read or write the file at `path`."""
    handle = os.open(path, flags)
    if handle != fd:  # it is the same when the code has closed `fd`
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
