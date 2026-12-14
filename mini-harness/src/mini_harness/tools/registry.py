from dataclasses import dataclass

from langchain_core.tools import BaseTool

from mini_harness.sandbox.base import Sandbox
from mini_harness.tools.bash.tool import bash_tool
from mini_harness.tools.file_edit.tool import edit_file_tool
from mini_harness.tools.filesystem.tools import filesystem_tools
from mini_harness.tools.web_search.tool import SearchClient, web_search_tool
from mini_harness.workspace.paths import Workspace


@dataclass(frozen=True)
class ToolContext:
    """Everything the tools need from the outside world."""

    workspace: Workspace
    sandbox: Sandbox
    search: SearchClient


def build_tools(context: ToolContext) -> list[BaseTool]:
    return [
        *filesystem_tools(context.workspace),
        edit_file_tool(context.workspace),
        bash_tool(context.sandbox),
        web_search_tool(context.search),
    ]
