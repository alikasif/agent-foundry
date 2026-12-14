from pathlib import Path

import pytest

from mini_harness.sandbox.docker.container import SandboxStartError, docker_sandbox


def test_missing_docker_program_is_a_start_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setenv("PATH", str(tmp_path))

    with (
        pytest.raises(SandboxStartError, match="docker"),
        docker_sandbox(tmp_path, "python:3.13-slim", network=False),
    ):
        pass
