from pathlib import Path

from mini_harness.sandbox.base import CommandResult
from mini_harness.tools.registry import ToolContext, build_tools
from mini_harness.workspace.paths import Workspace
from tests.fakes import FakeSandbox, FakeSearch


def test_build_tools_offers_the_six_tools(tmp_path: Path):
    sandbox = FakeSandbox(CommandResult(0, "", False))
    tools = build_tools(ToolContext(Workspace(tmp_path), sandbox, FakeSearch()))

    assert {tool.name for tool in tools} == {
        "read_file",
        "write_file",
        "list_files",
        "edit_file",
        "bash",
        "web_search",
    }
