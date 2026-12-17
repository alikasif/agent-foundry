import subprocess
import time
from collections.abc import Iterator
from pathlib import Path

import pytest

from mini_harness.sandbox.docker.container import (
    DockerSandbox,
    SandboxStartError,
    docker_sandbox,
    find_docker,
    running_container,
)
from tests.junctions import make_junction

pytestmark = pytest.mark.docker

IMAGE = "python:3.13-slim"
TEN_MB = 10 * 1024 * 1024


@pytest.fixture
def sandbox(tmp_path: Path) -> Iterator[DockerSandbox]:
    with docker_sandbox(tmp_path, IMAGE, network=False) as running:
        yield running


def running_commands(sandbox: DockerSandbox) -> str:
    list_them = "for f in /proc/[0-9]*/cmdline; do tr '\\0' ' ' <$f; echo; done"
    return sandbox.run(list_them, 20).output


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

    assert 1_000_000 < len(result.output.encode()) <= TEN_MB
    assert sandbox.run("echo still works", 20).output == "still works\n"


def test_very_long_command_runs(sandbox: DockerSandbox):
    result = sandbox.run("echo " + "a" * 100_000, 20)

    assert result.output == "a" * 100_000 + "\n"


def test_background_process_does_not_block(sandbox: DockerSandbox):
    started = time.monotonic()

    result = sandbox.run("sleep 30 & echo started", 20)

    assert result.output == "started\n"
    assert time.monotonic() - started < 5


def test_noisy_background_writer_does_not_break_the_next_command(
    sandbox: DockerSandbox,
):
    # Unlike plain `yes`, this loop does not stop when the disk is full.
    sandbox.run("(while true; do yes | head -c 1000000; done) & echo started", 20)

    result = sandbox.run("echo next; exit 7", 20)

    assert (result.exit_code, result.output) == (7, "next\n")


def test_child_that_ignores_the_stop_signal_is_gone_after_a_timeout(
    sandbox: DockerSandbox,
):
    sandbox.run("(trap '' TERM; exec sleep 4321) & wait", 2)

    assert "sleep 4321" not in running_commands(sandbox)


def test_leftover_background_process_is_gone_when_the_next_command_runs(
    sandbox: DockerSandbox,
):
    sandbox.run("sleep 4321 & echo started", 20)

    assert "sleep 4321" not in running_commands(sandbox)


def test_big_hidden_file_does_not_break_the_next_command(sandbox: DockerSandbox):
    sandbox.run("yes | head -c 20000000 > /output/.big", 20)

    result = sandbox.run("echo next", 20)

    assert (result.exit_code, result.output) == (0, "next\n")


def test_workspace_path_with_a_comma_is_mounted(tmp_path: Path):
    folder = tmp_path / "a,b"
    folder.mkdir()
    (folder / "note.txt").write_text("hi")

    with docker_sandbox(folder, IMAGE, network=False) as commas:
        output = commas.run("cat note.txt", 20).output

    assert output == "hi"


def test_a_junction_to_a_folder_outside_gives_the_container_no_access_to_it(
    tmp_path: Path,
):
    outside = tmp_path / "outside"
    (outside / ".git").mkdir(parents=True)
    (outside / ".git" / "HEAD").write_text("ref: refs/heads/main")
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    make_junction(link=workspace / "link", target=outside)

    with docker_sandbox(workspace, IMAGE, network=False) as boxed:
        read = boxed.run("cat link/.git/HEAD", 20)
        written = boxed.run("echo x > link/.git/HEAD", 20)

    assert read.exit_code != 0
    assert written.exit_code != 0
    assert (outside / ".git" / "HEAD").read_text() == "ref: refs/heads/main"


def test_no_network_by_default(sandbox: DockerSandbox):
    result = sandbox.run(
        "python -c \"import socket; socket.create_connection(('1.1.1.1', 53), 3)\"", 20
    )

    assert result.exit_code != 0


def test_network_is_available_when_asked_for(tmp_path: Path):
    with docker_sandbox(tmp_path, IMAGE, network=True) as online:
        result = online.run("cat /proc/net/dev", 20)

    assert "eth0" in result.output


def test_host_keys_are_not_visible(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "dummy-key-value")

    with docker_sandbox(tmp_path, IMAGE, network=False) as keyed:
        output = keyed.run("env", 20).output

    assert "PATH=" in output
    assert "dummy-key-value" not in output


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


def test_a_container_is_removed_even_when_ctrl_c_stops_the_removal(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """Ctrl+C reaches the docker program too, so the first removal is cut short."""
    real_run = subprocess.run
    cut_short: list[str] = []

    def run(command: list[str], **kwargs):
        if command[1:3] == ["rm", "-f"] and not cut_short:
            cut_short.append(command[3])
            raise KeyboardInterrupt
        return real_run(command, **kwargs)

    monkeypatch.setattr(subprocess, "run", run)
    with (
        pytest.raises(KeyboardInterrupt),
        running_container(find_docker(), tmp_path, IMAGE, network=False),
    ):
        pass

    assert cut_short
    assert not container_exists(cut_short[0])


def test_bad_image_reports_docker_message(tmp_path: Path):
    image = "mini-harness-no-such-image:0"

    with (
        pytest.raises(SandboxStartError, match=image),
        docker_sandbox(tmp_path, image, network=False),
    ):
        pass
