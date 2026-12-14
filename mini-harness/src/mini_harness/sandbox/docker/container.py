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
RUN_SCRIPT = """\
dir=$(mktemp -d -p /output)
cat >"$dir/command"
timeout -k 2 "$1" bash "$dir/command" >"$dir/output" 2>&1 </dev/null
code=$?
cat "$dir/output"
rm -r "$dir"
exit $code
"""


class SandboxStartError(RuntimeError):
    """The container could not be started; carries docker's own message."""


@dataclass(frozen=True)
class DockerSandbox:
    container: str

    def run(self, command: str, timeout: int) -> CommandResult:
        started = time.monotonic()
        done = subprocess.run(
            ["docker", "exec", "-i", self.container, "bash", "-c", RUN_SCRIPT]
            + ["bash", str(timeout)],
            input=command.encode("utf-8", errors="replace"),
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


@contextmanager
def docker_sandbox(
    workspace: Path, image: str, network: bool
) -> Iterator[DockerSandbox]:
    """Run a container with `workspace` mounted at /workspace; remove it on exit."""
    if shutil.which("docker") is None:
        raise SandboxStartError(
            "the docker program was not found; is Docker installed?"
        )
    name = f"mini-harness-{uuid.uuid4().hex[:8]}"
    try:
        start_container(name, workspace, image, network)
        yield DockerSandbox(name)
    finally:
        subprocess.run(["docker", "rm", "-f", name], capture_output=True, check=False)


def start_container(name: str, workspace: Path, image: str, network: bool) -> None:
    command = [
        "docker", "run", "--detach", "--rm", "--init",
        "--name", name, "--label", LABEL,
        "--memory", "1g", "--cpus", "2", "--pids-limit", "256",
        "--tmpfs", "/output:size=10m",
        "--mount", f"type=bind,source={workspace},target=/workspace",
        "--workdir", "/workspace",
    ]  # fmt: skip
    if not network:
        command += ["--network", "none"]
    command += [image, "sleep", "infinity"]
    started = subprocess.run(
        command,
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if started.returncode != 0:
        raise SandboxStartError(started.stderr.strip())
