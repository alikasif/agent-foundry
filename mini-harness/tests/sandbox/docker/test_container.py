import subprocess
import time
from collections.abc import Iterator
from pathlib import Path

import pytest

from mini_harness.sandbox.docker.container import (
    DockerSandbox,
    SandboxStartError,
    docker_sandbox,
)

pytestmark = pytest.mark.docker

IMAGE = "python:3.13-slim"
TEN_MB = 10 * 1024 * 1024


@pytest.fixture
def sandbox(tmp_path: Path) -> Iterator[DockerSandbox]:
    with docker_sandbox(tmp_path, IMAGE, network=False) as running:
        yield running


def container_exists(name: str) -> bool:
    listed = subprocess.run(
        ["docker", "ps", "-a", "--quiet", "--filter", f"name=^{name}$"],
        capture_output=True,
        text=True,
        check=True,
    )
    return bool(listed.stdout.strip())


def test_files_are_shared_both_ways(tmp_path: Path, sandbox: DockerSandbox):
    (tmp_path / "from_host.txt").write_text("hello")

    result = sandbox.run("cat from_host.txt && echo from_box > from_box.txt", 20)

    assert result.output == "hello"
    assert (tmp_path / "from_box.txt").read_text().strip() == "from_box"


def test_starts_in_workspace(sandbox: DockerSandbox):
    assert sandbox.run("pwd", 20).output.strip() == "/workspace"


def test_exit_code(sandbox: DockerSandbox):
    result = sandbox.run("echo bye; exit 3", 20)

    assert (result.exit_code, result.output, result.timed_out) == (3, "bye\n", False)


def test_quick_exit_with_code_124_is_not_a_timeout(sandbox: DockerSandbox):
    assert not sandbox.run("exit 124", 20).timed_out


@pytest.mark.parametrize("command", ["sleep 60", "trap '' TERM; sleep 60"])
def test_timeout_kills_command(sandbox: DockerSandbox, command: str):
    started = time.monotonic()

    result = sandbox.run(f"echo started; {command}", 2)

    assert result.timed_out
    assert result.output == "started\n"
    assert time.monotonic() - started < 10


def test_endless_output_is_capped(sandbox: DockerSandbox):
    result = sandbox.run("yes", 20)

    assert len(result.output.encode()) <= TEN_MB
    assert sandbox.run("echo still works", 20).output == "still works\n"


def test_very_long_command_runs(sandbox: DockerSandbox):
    result = sandbox.run("echo " + "a" * 100_000, 20)

    assert result.output == "a" * 100_000 + "\n"


def test_background_process_does_not_block(sandbox: DockerSandbox):
    started = time.monotonic()

    result = sandbox.run("sleep 30 & echo started", 20)

    assert result.output == "started\n"
    assert time.monotonic() - started < 5


def test_no_network_by_default(sandbox: DockerSandbox):
    result = sandbox.run(
        "python -c \"import socket; socket.create_connection(('1.1.1.1', 53), 3)\"", 20
    )

    assert result.exit_code != 0


def test_network_is_available_when_asked_for(tmp_path: Path):
    with docker_sandbox(tmp_path, IMAGE, network=True) as online:
        result = online.run("cat /proc/net/dev", 20)

    assert "eth0" in result.output


def test_host_keys_are_not_visible(
    sandbox: DockerSandbox, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setenv("OPENROUTER_API_KEY", "dummy-key-value")

    assert "dummy-key-value" not in sandbox.run("env", 20).output


def test_container_is_removed_after_exit(tmp_path: Path):
    with docker_sandbox(tmp_path, IMAGE, network=False) as sandbox:
        assert container_exists(sandbox.container)

    assert not container_exists(sandbox.container)


def test_container_is_removed_after_error(tmp_path: Path):
    names: list[str] = []

    with (
        pytest.raises(KeyboardInterrupt),
        docker_sandbox(tmp_path, IMAGE, network=False) as sandbox,
    ):
        names.append(sandbox.container)
        raise KeyboardInterrupt

    assert not container_exists(names[0])


def test_bad_image_reports_docker_message(tmp_path: Path):
    image = "mini-harness-no-such-image:0"

    with (
        pytest.raises(SandboxStartError, match=image),
        docker_sandbox(tmp_path, image, network=False),
    ):
        pass
