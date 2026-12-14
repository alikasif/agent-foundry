from typing import Annotated

from langchain_core.tools import BaseTool, tool
from pydantic import Field

from mini_harness.sandbox.base import Sandbox
from mini_harness.tools.errors import ToolError


def bash_tool(sandbox: Sandbox) -> BaseTool:
    @tool
    def bash(
        command: str, timeout_seconds: Annotated[int, Field(ge=1, le=600)] = 60
    ) -> str:
        """Run a shell command in a Linux container and return its exit code and output.

        The command starts in /workspace, the workspace folder. cd and variables do
        not carry over to the next command, but files do. A command that runs longer
        than timeout_seconds is stopped. Background processes are stopped when the
        command ends.
        """
        try:
            result = sandbox.run(command, timeout_seconds)
        except UnicodeEncodeError as error:
            raise ToolError("command cannot be encoded as UTF-8") from error
        if result.timed_out:
            raise ToolError(
                f"timed out after {timeout_seconds}s. Output so far:\n{result.output}"
            )
        return f"exit code: {result.exit_code}\n{result.output}"

    return bash
