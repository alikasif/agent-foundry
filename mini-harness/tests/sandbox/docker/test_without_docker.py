import sys
from pathlib import Path

import pytest

from mini_harness.sandbox.docker.container import (
    DockerSandbox,
    SandboxStartError,
    docker_sandbox,
    find_docker,
)

NO_CURRENT_FOLDER = "NoDefaultCurrentDirectoryInExePath"


def test_missing_docker_program_is_a_start_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setenv("PATH", str(tmp_path))

    with (
        pytest.raises(SandboxStartError, match="docker"),
        docker_sandbox(tmp_path, "python:3.13-slim", network=False),
    ):
        pass


@pytest.mark.skipif(
    sys.platform != "win32", reason="only Windows looks in the current folder first"
)
def test_docker_in_the_current_folder_is_not_used(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    current = tmp_path / "current"
    on_path = tmp_path / "on_path"
    for folder in (current, on_path):
        folder.mkdir()
        (folder / "docker.exe").write_bytes(b"")
    monkeypatch.chdir(current)
    monkeypatch.setenv("PATH", str(on_path))
    # find_docker sets this variable; the setenv/delenv pair makes monkeypatch put
    # it back to "not set" afterwards, so other tests are not affected.
    monkeypatch.setenv(NO_CURRENT_FOLDER, "")
    monkeypatch.delenv(NO_CURRENT_FOLDER)

    assert Path(find_docker()) == on_path / "docker.exe"


def test_unencodable_command_is_rejected_before_docker_runs():
    with pytest.raises(UnicodeEncodeError):
        DockerSandbox("no-such-container", "docker").run("echo \ud800", 5)
