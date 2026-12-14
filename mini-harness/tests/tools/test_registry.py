from pathlib import Path

from mini_harness.tools.registry import ToolContext, build_tools
from mini_harness.workspace.paths import Workspace


def test_build_tools_offers_the_file_tools(tmp_path: Path):
    tools = build_tools(ToolContext(Workspace(tmp_path)))

    assert {tool.name for tool in tools} == {
        "read_file",
        "write_file",
        "list_files",
        "edit_file",
    }
