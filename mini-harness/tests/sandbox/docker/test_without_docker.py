import os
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


@pytest.fixture(autouse=True)
def restore_search_variable(monkeypatch: pytest.MonkeyPatch) -> None:
    """find_docker sets this variable; start each test without it, and let
    monkeypatch put it back to how it was afterwards."""
    monkeypatch.setenv(NO_CURRENT_FOLDER, "")
    monkeypatch.delenv(NO_CURRENT_FOLDER)


def test_missing_docker_program_is_a_start_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setenv("PATH", str(tmp_path))

    with (
        pytest.raises(SandboxStartError, match="docker"),
        docker_sandbox(tmp_path, "python:3.13-slim", network=False),
    ):
        pass


WINDOWS_ONLY = pytest.mark.skipif(
    sys.platform != "win32", reason="only Windows looks in the current folder first"
)


@WINDOWS_ONLY
@pytest.mark.parametrize("first_entry", ["", ".", '"."'])
def test_docker_in_the_current_folder_is_not_used(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, first_entry: str
):
    current = tmp_path / "current"
    on_path = tmp_path / "on_path"
    for folder in (current, on_path):
        folder.mkdir()
        (folder / "docker.exe").write_bytes(b"")
    monkeypatch.chdir(current)
    monkeypatch.setenv("PATH", f"{first_entry}{os.pathsep}{on_path}")

    assert Path(find_docker()) == on_path / "docker.exe"


@WINDOWS_ONLY
def test_path_without_an_absolute_folder_finds_no_docker(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    (tmp_path / "docker.exe").write_bytes(b"")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("PATH", ".")

    with pytest.raises(SandboxStartError, match="docker"):
        find_docker()


def test_unencodable_command_is_rejected_before_docker_runs():
    with pytest.raises(UnicodeEncodeError):
        DockerSandbox("no-such-container", "docker").run("echo \ud800", 5)
