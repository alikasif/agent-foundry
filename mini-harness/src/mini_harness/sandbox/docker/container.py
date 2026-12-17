import os
import shutil
import subprocess
import time
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from mini_harness.sandbox.base import CommandResult

LABEL = "mini-harness"
TIMEOUT_EXIT_CODES = (124, 137)  # `timeout` ran out, or it had to kill the command

# Run one command inside the container. Its output goes to a small in-memory disk
# first: that caps endless output at 10 MB and keeps background processes from
# holding the pipe open, so `docker exec` can return. The command arrives on stdin
# because Windows rejects command lines over about 32,000 characters.
# `kill -9 -1` stops every process the command left behind (background jobs, or a
# child that ignored the stop signal) before the next command runs. Without it, a
# leftover process could keep the disk full. It spares this script and PID 1.
RUN_SCRIPT = """\
find /output -mindepth 1 -delete
cat >/output/command || exit 1
timeout -k 2 "$1" bash /output/command >/output/result 2>&1 </dev/null
code=$?
kill -9 -1
cat /output/result
exit $code
"""

# PID 1 must be a bash that survives `kill -9 -1` and also reaps finished orphans.
IDLE_COMMAND = ["bash", "-c", "while true; do sleep infinity; done"]


class SandboxStartError(RuntimeError):
    """The container could not be started; carries docker's own message."""


@dataclass(frozen=True)
class DockerSandbox:
    container: str
    docker: str  # full path of the docker program

    def run(self, command: str, timeout: int) -> CommandResult:
        started = time.monotonic()
        done = subprocess.run(
            [self.docker, "exec", "-i", self.container, "bash", "-c", RUN_SCRIPT]
            + ["bash", str(timeout)],
            input=command.encode("utf-8"),
            capture_output=True,
            check=False,
        )
        output = done.stdout.decode("utf-8", errors="replace")
        timed_out = (
            done.returncode in TIMEOUT_EXIT_CODES
            and time.monotonic() - started >= timeout
        )
        if not timed_out:
            # Docker's own complaints, such as a container that has died.
            output += done.stderr.decode("utf-8", errors="replace")
        return CommandResult(done.returncode, output, timed_out)


def find_docker() -> str:
    """Return the full path of the docker program, or raise SandboxStartError.

    Windows looks in the current folder before PATH, and the current folder may be
    the workspace, where a command could plant its own docker.exe and have it run
    on the host. This variable makes the search skip the current folder, and only
    the absolute PATH entries are searched, since a blank or "." entry means the
    current folder too.
    """
    os.environ["NoDefaultCurrentDirectoryInExePath"] = "1"
    entries = (
        entry.strip('"') for entry in os.environ.get("PATH", "").split(os.pathsep)
    )
    absolute_entries = [entry for entry in entries if os.path.isabs(entry)]
    docker = shutil.which("docker", path=os.pathsep.join(absolute_entries))
    if docker is None:
        raise SandboxStartError(
            "the docker program was not found; is Docker installed?"
        )
    return docker


@contextmanager
def running_container(
    docker: str, workspace: Path, image: str, network: bool
) -> Iterator[str]:
    """Run a container with `workspace` mounted at /workspace; remove it on exit.

    Yields the container's name.
    """
    name = f"mini-harness-{uuid.uuid4().hex[:8]}"
    try:
        start_container(docker, name, workspace, image, network)
        yield name
    finally:
        try:
            remove_container(docker, name)
        except KeyboardInterrupt:
            # Ctrl+C reaches the docker program too, and stops the removal.
            remove_container(docker, name)
            raise


def remove_container(docker: str, name: str) -> None:
    """Remove a container, running or not."""
    subprocess.run([docker, "rm", "-f", name], capture_output=True, check=False)


@contextmanager
def docker_sandbox(
    workspace: Path, image: str, network: bool
) -> Iterator[DockerSandbox]:
    """Run a container that shell commands can be sent to; remove it on exit."""
    docker = find_docker()
    with running_container(docker, workspace, image, network) as name:
        yield DockerSandbox(name, docker)


def start_container(
    docker: str, name: str, workspace: Path, image: str, network: bool
) -> None:
    command = [
        docker, "run", "--detach", "--rm",
        "--name", name, "--label", LABEL,
        "--memory", "1g", "--cpus", "2", "--pids-limit", "256",
        "--tmpfs", "/output:size=10m",
        "--mount", f'type=bind,"source={workspace}",target=/workspace',
        "--workdir", "/workspace",
    ]  # fmt: skip
    if not network:
        command += ["--network", "none"]
    command += [image, *IDLE_COMMAND]
    started = subprocess.run(
        command,
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if started.returncode != 0:
        raise SandboxStartError(started.stderr.strip())
