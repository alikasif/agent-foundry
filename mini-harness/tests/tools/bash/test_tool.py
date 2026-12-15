import pytest
from pydantic import ValidationError

from mini_harness.sandbox.base import CommandResult
from mini_harness.sandbox.docker.container import DockerSandbox
from mini_harness.tools.bash.tool import bash_tool
from mini_harness.tools.errors import ToolError
from tests.fakes import FakeSandbox


def test_bash_reports_exit_code_and_output():
    sandbox = FakeSandbox(CommandResult(exit_code=3, output="oops\n", timed_out=False))

    result = bash_tool(sandbox).invoke({"command": "make"})

    assert result == "exit code: 3\noops\n"
    assert sandbox.commands == [("make", 60)]


def test_bash_timeout_is_tool_error():
    sandbox = FakeSandbox(CommandResult(exit_code=124, output="so far", timed_out=True))

    with pytest.raises(ToolError, match="timed out after 5s") as error:
        bash_tool(sandbox).invoke({"command": "sleep 60", "timeout_seconds": 5})

    assert "so far" in str(error.value)


def test_bash_command_that_cannot_be_encoded_is_a_tool_error():
    # The command fails to encode before docker is called, so this needs no Docker.
    sandbox = DockerSandbox("no-such-container", "docker")

    with pytest.raises(ToolError, match="UTF-8"):
        bash_tool(sandbox).invoke({"command": "echo \ud800"})


@pytest.mark.parametrize("seconds", [0, 601])
def test_bash_rejects_timeout_out_of_range(seconds: int):
    sandbox = FakeSandbox(CommandResult(0, "", False))

    with pytest.raises(ValidationError):
        bash_tool(sandbox).invoke({"command": "ls", "timeout_seconds": seconds})

    assert sandbox.commands == []
