import json
import queue
import subprocess
import threading
from collections.abc import Iterator
from contextlib import ExitStack, contextmanager
from pathlib import Path
from typing import IO, Literal

from pydantic import BaseModel, TypeAdapter

from mini_harness.sandbox.base import CodeResult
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


DriverMessage = TypeAdapter[Ready | Done](Ready | Done)


class BadLine(RuntimeError):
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
        self._lines: queue.Queue[bytes] = queue.Queue(maxsize=QUEUED_LINES)
        # A thread does the reading, as a blocked read cannot be interrupted by
        # Ctrl+C on Windows. The main thread waits on the queue instead.
        self._reader = threading.Thread(target=self._read, args=(process.stdout,))
        self._reader.daemon = True
        self._reader.start()

    def send(self, message: dict[str, str]) -> None:
        """Send a block to the driver."""
        assert self._process.stdin  # it is a PIPE
        line = json.dumps(message).encode("utf-8") + b"\n"
        try:
            self._process.stdin.write(line)
            self._process.stdin.flush()
        except OSError as error:  # Windows raises a plain OSError, not BrokenPipe
            raise RuntimeError("the code session has ended") from error

    def receive(self) -> Ready | Done | None:
        """The next message, or None once the driver has ended."""
        line = self._next_line()
        if not line:
            return None
        if len(line) > MAX_LINE_BYTES:
            raise RuntimeError("the code session sent a line over 10 MB")
        try:
            return DriverMessage.validate_python(json.loads(line))
        except ValueError as error:  # bad JSON or a message of the wrong shape
            raise BadLine(line) from error

    def wait_until_ready(self) -> None:
        """Wait for the driver's first message; if it is not "ready", say why."""
        try:
            first = self.receive()
        except BadLine as bad:
            # Docker's own errors, such as a missing python3, are plain text.
            raise SandboxStartError(bad.text) from bad
        if not isinstance(first, Ready):
            raise SandboxStartError("the code driver did not start")

    def close(self) -> None:
        """Kill the driver and wait for the reading thread to see its output end."""
        self._process.kill()
        while self._reader.is_alive():
            # The thread may be waiting for room in the full queue.
            while not self._lines.empty():
                self._lines.get_nowait()
            self._reader.join(timeout=0.05)

    def _read(self, stdout: IO[bytes]) -> None:
        while line := stdout.readline(MAX_LINE_BYTES + 1):
            self._lines.put(line)
        self._lines.put(b"")

    def _next_line(self) -> bytes:
        while True:
            try:
                return self._lines.get(timeout=POLL_SECONDS)
            except queue.Empty:
                continue


class DockerCodeSession:
    """Runs code in a container that starts with the first block."""

    def __init__(self, docker: str, workspace: Path, image: str, network: bool) -> None:
        self._docker = docker
        self._workspace = workspace
        self._image = image
        self._network = network
        self._stack = ExitStack()  # what to stop and remove: the driver, the container
        self._link: Link | None = None

    def run(self, language: str, code: str) -> CodeResult:
        """Run a block, starting the container first if this is the first."""
        link = self._link or self._start()
        link.send({"language": language, "code": code})
        reply = link.receive()
        if reply is None:
            raise RuntimeError("the code session ended while the code was running")
        if isinstance(reply, Done):
            return CodeResult(reply.stdout, reply.stderr, reply.exception, reply.final)
        raise RuntimeError(f"the code session sent {reply.type!r}, not 'done'")

    def close(self) -> None:
        """Stop the driver and remove the container."""
        self._stack.close()
        self._link = None

    def _start(self) -> Link:
        """Start the container and the driver, and wait until the driver is ready."""
        name = self._stack.enter_context(
            running_container(self._docker, self._workspace, self._image, self._network)
        )
        # The driver starts in / so that its own imports cannot pick up a module of
        # the same name from the workspace, such as json.py. It then moves itself.
        process = self._stack.enter_context(
            subprocess.Popen(
                [self._docker, "exec", "-i", "--workdir", "/"]
                + [name, "python3", "-c", DRIVER_SOURCE],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,  # so a start error reaches the host
            )
        )
        link = Link(process)
        # Runs before the Popen closes the pipes, which the reading thread uses.
        self._stack.callback(link.close)
        link.wait_until_ready()
        self._link = link
        return link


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
