import json
import math
import queue
import subprocess
import threading
import time
from collections.abc import Iterator, Mapping
from contextlib import ExitStack, contextmanager, suppress
from pathlib import Path
from typing import IO, Literal

from pydantic import BaseModel, ConfigDict, TypeAdapter

from mini_harness.sandbox.base import CodeResult, Search
from mini_harness.sandbox.docker.container import (
    SandboxStartError,
    find_docker,
    running_container,
)

# The driver is sent as an argument of `python3 -c`, so it works in any image that
# has Python. Windows limits a command line to about 32,000 characters.
DRIVER_SOURCE = Path(__file__).with_name("driver.py").read_text(encoding="utf-8")
MAX_LINE_BYTES = 10 * 1024 * 1024
QUEUED_LINES = 2  # the reader waits when this many lines are unread
POLL_SECONDS = 0.2  # the longest the main thread waits before it can see Ctrl+C
# The driver stops bash and awk at their time limit. It gets this long on top to
# say so, and then the session is restarted. Python has no such stop.
DRIVER_GRACE_SECONDS = 10
ENDED = (
    "the code session ended while the code was running "
    "(it may have run out of memory or been killed)"
)
RESTARTED = "The session was restarted: variables and installed packages are gone."


class Ready(BaseModel):
    """The driver is started and waiting for blocks."""

    type: Literal["ready"]


class Done(BaseModel):
    """The driver has run a block."""

    type: Literal["done"]
    stdout: str
    stderr: str
    exception: str | None
    final: str | None


class SearchRequest(BaseModel):
    """The code in the driver wants to search the web.

    Strict: the code can write to the link, so a count of "5" or True is not a count.
    """

    model_config = ConfigDict(strict=True)

    type: Literal["search"]
    query: str
    max_results: int


DriverMessage = TypeAdapter[Ready | Done | SearchRequest](Ready | Done | SearchRequest)


class SessionEnded(RuntimeError):
    """The driver can no longer be used. The message says why."""


class BadLine(SessionEnded):
    """A line from the driver that is not a message. Carries the start of it."""

    def __init__(self, line: bytes) -> None:
        self.text = line[:1000].decode("utf-8", errors="replace").strip()
        super().__init__(f"the code session sent a bad line: {self.text!r}")


class Link:
    """The pipes to the driver. Each message is one line of JSON.

    The code the driver runs can write to the link too, so nothing that arrives
    on it is trusted: lines are limited in size and number, and checked.
    """

    def __init__(self, process: subprocess.Popen[bytes]) -> None:
        assert process.stdin and process.stdout  # both are PIPE
        self._process = process
        self._stdin = process.stdin
        self._lines: queue.Queue[bytes] = queue.Queue(maxsize=QUEUED_LINES)
        # A thread does the reading, as a blocked read cannot be interrupted by
        # Ctrl+C on Windows. The main thread waits on the queue instead.
        self._reader = threading.Thread(target=self._read, args=(process.stdout,))
        self._reader.daemon = True
        self._reader.start()

    def send(self, message: Mapping[str, object], deadline: float = math.inf) -> None:
        """Send a block, or the reply to a search, to the driver.

        A driver that does not read leaves the write blocked once the pipe is
        full. So the driver is killed at `deadline` (of time.monotonic), and the
        write fails. Raises TimeoutError if that is why.
        """
        line = json.dumps(message).encode("utf-8") + b"\n"
        timed_out = threading.Event()
        timer = threading.Timer(
            max(deadline - time.monotonic(), 0), self._kill, args=(timed_out,)
        )
        if deadline != math.inf:
            timer.start()
        try:
            self._stdin.write(line)
            self._stdin.flush()
        except OSError as error:  # Windows raises a plain OSError, not BrokenPipe
            if timed_out.is_set():
                raise TimeoutError from error
            raise SessionEnded("the code session has ended") from error
        finally:
            timer.cancel()

    def receive(
        self, deadline: float = math.inf
    ) -> Ready | Done | SearchRequest | None:
        """The next message, or None once the driver has ended.

        Raises TimeoutError if the time `deadline` (of time.monotonic) comes first.
        """
        line = self._next_line(deadline)
        if not line:
            return None
        if len(line) > MAX_LINE_BYTES:
            raise SessionEnded("the code session sent a line over 10 MB")
        try:
            return DriverMessage.validate_python(json.loads(line))
        # A message of the wrong shape, bad JSON, or JSON nested too deep to read
        except (ValueError, RecursionError) as error:
            raise BadLine(line) from error

    def wait_until_ready(self) -> None:
        """Wait for the driver's first message; if it is not "ready", say why."""
        try:
            first = self.receive()
        except BadLine as bad:
            # Docker's own errors, such as a missing python3, are plain text.
            raise SandboxStartError(bad.text) from bad
        except SessionEnded as ended:  # a first line over 10 MB
            raise SandboxStartError(str(ended)) from ended
        if not isinstance(first, Ready):
            raise SandboxStartError("the code driver did not start")

    def _kill(self, timed_out: threading.Event) -> None:
        timed_out.set()
        self._process.kill()

    def close(self) -> None:
        """Kill the driver and wait for the reading thread to see its output end."""
        self._process.kill()
        with suppress(OSError):  # a block that could not be sent fails to flush again
            self._stdin.close()
        while self._reader.is_alive():
            # The thread may be waiting for room in the full queue.
            while not self._lines.empty():
                self._lines.get_nowait()
            self._reader.join(timeout=0.05)

    def _read(self, stdout: IO[bytes]) -> None:
        while line := stdout.readline(MAX_LINE_BYTES + 1):
            self._lines.put(line)
        self._lines.put(b"")

    def _next_line(self, deadline: float) -> bytes:
        while (left := deadline - time.monotonic()) > 0:
            try:
                return self._lines.get(timeout=min(POLL_SECONDS, left))
            except queue.Empty:
                continue
        raise TimeoutError


class DockerCodeSession:
    """Runs code in a container that starts with the first block."""

    def __init__(self, docker: str, workspace: Path, image: str, network: bool) -> None:
        self._docker = docker
        self._workspace = workspace
        self._image = image
        self._network = network
        self._stack = ExitStack()  # what to stop and remove: the driver, the container
        self._link: Link | None = None

    def run(self, language: str, code: str, timeout: int, search: Search) -> CodeResult:
        """Run a block, starting the container first if this is the first.

        The code's searches are answered by `search`, and their time does not
        count towards `timeout`. An exception from `search` is not caught.

        If the session cannot go on (the code ran over its limit, or killed the
        driver), the container is removed, the result says so, and the next block
        starts a new container.
        """
        link = self._link or self._start()
        try:
            grace = 0 if language == "python" else DRIVER_GRACE_SECONDS
            deadline = time.monotonic() + timeout + grace
            link.send(
                {"language": language, "code": code, "timeout": timeout}, deadline
            )
            reply = link.receive(deadline)
            while isinstance(reply, SearchRequest):
                searching_since = time.monotonic()
                answer = search(reply.query, reply.max_results)
                deadline += time.monotonic() - searching_since
                link.send({"results": answer.results, "error": answer.error}, deadline)
                reply = link.receive(deadline)
        except TimeoutError:
            return self._restart(f"timed out after {timeout}s")
        except SessionEnded as ended:
            return self._restart(str(ended))
        if reply is None:
            return self._restart(ENDED)
        if not isinstance(reply, Done):
            return self._restart(f"the code session sent {reply.type!r}, not 'done'")
        return CodeResult(reply.stdout, reply.stderr, reply.exception, reply.final)

    def close(self) -> None:
        """Stop the driver and remove the container."""
        self._stack.close()
        self._link = None

    def _restart(self, reason: str) -> CodeResult:
        """Remove the container, and say why in the result."""
        self.close()
        return CodeResult("", "", f"{reason}. {RESTARTED}", None)

    def _start(self) -> Link:
        """Start the container and the driver, and wait until the driver is ready."""
        link = Link(self._launch_driver())
        # Runs before the Popen closes the pipes, which the reading thread uses.
        self._stack.callback(link.close)
        link.wait_until_ready()
        self._link = link
        return link

    def _launch_driver(self) -> subprocess.Popen[bytes]:
        """Start the container, and run the driver in it."""
        name = self._stack.enter_context(
            running_container(self._docker, self._workspace, self._image, self._network)
        )
        # The driver starts in / so that its own imports cannot pick up a module of
        # the same name from the workspace, such as json.py. It then moves itself.
        return self._stack.enter_context(
            subprocess.Popen(
                [self._docker, "exec", "-i", "--workdir", "/"]
                + [name, "python3", "-c", DRIVER_SOURCE],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,  # so a start error reaches the host
            )
        )


@contextmanager
def docker_code_session(
    workspace: Path, image: str, network: bool
) -> Iterator[DockerCodeSession]:
    """Run code in a container with `workspace` mounted at /workspace.

    The container and the driver in it start with the first block, and are
    removed when the `with` block ends.
    """
    session = DockerCodeSession(find_docker(), workspace, image, network)
    try:
        yield session
    finally:
        session.close()
