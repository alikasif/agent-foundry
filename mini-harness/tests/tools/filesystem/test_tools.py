from pathlib import Path

import pytest
from langchain_core.tools import BaseTool

from mini_harness.sandbox.docker.container import docker_sandbox
from mini_harness.tools.errors import ToolError
from mini_harness.tools.filesystem.tools import filesystem_tools
from mini_harness.workspace.paths import Workspace


def tools_for(folder: Path) -> dict[str, BaseTool]:
    return {tool.name: tool for tool in filesystem_tools(Workspace(folder))}


def test_read_file(tmp_path: Path):
    (tmp_path / "notes.txt").write_text("hello\nworld", encoding="utf-8")

    assert tools_for(tmp_path)["read_file"].invoke({"path": "notes.txt"}) == (
        "hello\nworld"
    )


def test_list_files_marks_folders(tmp_path: Path):
    (tmp_path / "b.txt").write_text("")
    (tmp_path / "a").mkdir()

    assert tools_for(tmp_path)["list_files"].invoke({}) == "a/\nb.txt"


def test_list_files_says_so_when_the_folder_is_empty(tmp_path: Path):
    assert tools_for(tmp_path)["list_files"].invoke({}) == "(empty folder)"


def test_list_files_in_a_subfolder(tmp_path: Path):
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "a.txt").write_text("")

    assert tools_for(tmp_path)["list_files"].invoke({"path": "docs"}) == "a.txt"


@pytest.mark.docker
def test_list_files_survives_a_symlink_made_in_the_container(tmp_path: Path):
    (tmp_path / "real.txt").write_text("hi")
    with docker_sandbox(tmp_path, "python:3.13-slim", network=False) as sandbox:
        sandbox.run("ln -s real.txt link.txt", 20)

    assert tools_for(tmp_path)["list_files"].invoke({}) == "link.txt\nreal.txt"


def test_missing_file_is_a_tool_error(tmp_path: Path):
    with pytest.raises(ToolError, match="nothing.txt"):
        tools_for(tmp_path)["read_file"].invoke({"path": "nothing.txt"})


def test_reading_a_folder_is_a_tool_error(tmp_path: Path):
    (tmp_path / "docs").mkdir()

    with pytest.raises(ToolError, match="docs: is a folder, not a file; list_files"):
        tools_for(tmp_path)["read_file"].invoke({"path": "docs"})


def test_reading_a_binary_file_is_a_tool_error(tmp_path: Path):
    (tmp_path / "image.bin").write_bytes(b"\xff\xfe\x00\x80")

    with pytest.raises(ToolError, match="image.bin"):
        tools_for(tmp_path)["read_file"].invoke({"path": "image.bin"})


def test_listing_a_missing_folder_is_a_tool_error(tmp_path: Path):
    with pytest.raises(ToolError, match="nowhere"):
        tools_for(tmp_path)["list_files"].invoke({"path": "nowhere"})


def test_reading_outside_the_workspace_is_a_tool_error(tmp_path: Path):
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    (tmp_path / "secret.txt").write_text("secret")

    with pytest.raises(ToolError, match="secret.txt") as error:
        tools_for(workspace)["read_file"].invoke({"path": "../secret.txt"})

    assert str(tmp_path) not in str(error.value)


def test_error_messages_do_not_leak_host_paths(tmp_path: Path):
    with pytest.raises(ToolError) as error:
        tools_for(tmp_path)["read_file"].invoke({"path": "nothing.txt"})

    assert str(tmp_path) not in str(error.value)


@pytest.mark.parametrize("tool_name", ["read_file", "list_files"])
def test_a_path_with_a_null_character_is_a_tool_error(tmp_path: Path, tool_name: str):
    with pytest.raises(ToolError, match="null"):
        tools_for(tmp_path)[tool_name].invoke({"path": "a\0b"})


def test_write_creates_folders_and_uses_unix_newlines(tmp_path: Path):
    result = tools_for(tmp_path)["write_file"].invoke(
        {"path": "docs/new/a.txt", "content": "one\r\ntwo\n"}
    )

    assert result == "Wrote 2 lines to docs/new/a.txt"
    assert (tmp_path / "docs" / "new" / "a.txt").read_bytes() == b"one\ntwo\n"


@pytest.mark.parametrize("content, lines", [("a\nb\n", 2), ("a\nb", 2), ("", 0)])
def test_write_counts_lines_of_text(tmp_path: Path, content: str, lines: int):
    result = tools_for(tmp_path)["write_file"].invoke(
        {"path": "a.txt", "content": content}
    )

    assert result == f"Wrote {lines} lines to a.txt"


def test_write_replaces_an_existing_file(tmp_path: Path):
    (tmp_path / "a.txt").write_text("old old old")

    tools_for(tmp_path)["write_file"].invoke({"path": "a.txt", "content": "new"})

    assert (tmp_path / "a.txt").read_bytes() == b"new"


def test_write_outside_workspace_is_tool_error(tmp_path: Path):
    workspace = tmp_path / "workspace"
    workspace.mkdir()

    with pytest.raises(ToolError, match="escape.txt") as error:
        tools_for(workspace)["write_file"].invoke(
            {"path": "../escape.txt", "content": "x"}
        )

    assert not (tmp_path / "escape.txt").exists()
    assert str(tmp_path) not in str(error.value)


def test_write_to_a_folder_is_a_tool_error(tmp_path: Path):
    (tmp_path / "docs").mkdir()

    with pytest.raises(ToolError, match="docs: is a folder, not a file; list_files"):
        tools_for(tmp_path)["write_file"].invoke({"path": "docs", "content": "x"})


def test_write_text_that_cannot_be_encoded_keeps_the_old_file(tmp_path: Path):
    (tmp_path / "a.txt").write_text("keep me")

    with pytest.raises(ToolError, match="a.txt"):
        tools_for(tmp_path)["write_file"].invoke(
            {"path": "a.txt", "content": "bad \ud800"}
        )

    assert (tmp_path / "a.txt").read_text() == "keep me"


@pytest.mark.parametrize(
    "tool_name, arguments",
    [
        ("read_file", {"path": ".git/config"}),
        ("write_file", {"path": ".git/config", "content": "x"}),
        ("list_files", {"path": ".git"}),
    ],
)
def test_the_git_folder_is_off_limits_and_the_model_is_told_so(
    tmp_path: Path, tool_name: str, arguments: dict[str, str]
):
    (tmp_path / ".git").mkdir()
    (tmp_path / ".git" / "config").write_text("original")

    with pytest.raises(ToolError, match=r"\.git is off limits"):
        tools_for(tmp_path)[tool_name].invoke(arguments)

    assert (tmp_path / ".git" / "config").read_text() == "original"


@pytest.mark.parametrize("path", [".git.", ".git ", "new/.git./config"])
def test_write_file_cannot_create_a_git_folder_by_a_windows_spelling(
    tmp_path: Path, path: str
):
    with pytest.raises(ToolError, match=r"\.git is off limits"):
        tools_for(tmp_path)["write_file"].invoke({"path": path, "content": "x"})

    assert list(tmp_path.iterdir()) == []
