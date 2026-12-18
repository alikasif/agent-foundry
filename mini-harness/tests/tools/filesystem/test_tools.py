import re
from pathlib import Path

import pytest
from langchain_core.tools import BaseTool
from pydantic import ValidationError

from mini_harness.agent.steps import RESULT_LIMIT, cut
from mini_harness.sandbox.docker.container import docker_sandbox
from mini_harness.tools.errors import ToolError
from mini_harness.tools.filesystem.tools import filesystem_tools
from mini_harness.workspace.paths import Workspace
from tests.fakes import FakeSave


def tools_for(folder: Path) -> dict[str, BaseTool]:
    return {tool.name: tool for tool in filesystem_tools(Workspace(folder))}


def test_read_file(tmp_path: Path):
    (tmp_path / "notes.txt").write_text("hello\nworld", encoding="utf-8")

    assert tools_for(tmp_path)["read_file"].invoke({"path": "notes.txt"}) == (
        "hello\nworld"
    )


# --- read_file in parts ---


def numbered_rows(count: int) -> str:
    return "".join(f"row {number:04d}\n" for number in range(1, count + 1))


def read(folder: Path, **arguments: int) -> str:
    return tools_for(folder)["read_file"].invoke({"path": "big.txt", **arguments})


def read_in_parts(folder: Path) -> list[str]:
    """Every part of big.txt, each read from the start_line the last one named."""
    parts, start_line = [], 1
    while True:
        part = read(folder, start_line=start_line)
        parts.append(part)
        next_start = re.search(r"go on with start_line=(\d+)\]$", part)
        if next_start is None:
            return parts
        start_line = int(next_start.group(1))


def test_a_file_that_fits_is_returned_exactly_as_before(tmp_path: Path):
    text = "x" * RESULT_LIMIT
    (tmp_path / "big.txt").write_text(text, encoding="utf-8")

    assert read(tmp_path) == text


def test_an_empty_file_is_empty_with_or_without_a_line_count(tmp_path: Path):
    (tmp_path / "big.txt").write_text("")

    assert read(tmp_path) == ""
    assert read(tmp_path, max_lines=5) == ""


def test_a_big_file_comes_back_in_parts_of_whole_lines_ending_in_a_note(
    tmp_path: Path,
):
    (tmp_path / "big.txt").write_text(numbered_rows(5_000))

    part = read(tmp_path)

    match = re.fullmatch(
        r"(row \d{4}\n)+\[lines 1 to ([\d,]+) of 5,000; go on with start_line=(\d+)\]",
        part,
    )
    assert match
    shown = int(match.group(2).replace(",", ""))
    assert int(match.group(3)) == shown + 1
    assert part.count("\n") == shown
    assert shown > 1_500
    assert len(part) <= RESULT_LIMIT


def test_reading_part_by_part_gives_back_every_line_exactly_once(tmp_path: Path):
    text = numbered_rows(5_000)
    (tmp_path / "big.txt").write_text(text)

    parts = read_in_parts(tmp_path)

    assert len(parts) > 2
    notes = re.compile(
        r"\[lines [\d,]+ to [\d,]+ of 5,000; go on with start_line=\d+\]$"
    )
    assert "".join(notes.sub("", part) for part in parts) == text


def test_no_part_is_long_enough_to_be_saved_again(tmp_path: Path):
    (tmp_path / "big.txt").write_text(numbered_rows(5_000) + "z" * 50_000)
    save = FakeSave()

    for part in read_in_parts(tmp_path):
        assert cut(part, RESULT_LIMIT, save) == part

    assert save.texts == []


def test_start_line_and_max_lines_choose_the_part(tmp_path: Path):
    (tmp_path / "big.txt").write_text("a\nb\nc\nd\n")

    assert read(tmp_path, start_line=2, max_lines=2) == (
        "b\nc\n[lines 2 to 3 of 4; go on with start_line=4]"
    )


def test_a_part_that_reaches_the_end_has_no_note(tmp_path: Path):
    (tmp_path / "big.txt").write_text("a\nb\nc\nd")

    assert read(tmp_path, start_line=3) == "c\nd"
    assert read(tmp_path, start_line=3, max_lines=50) == "c\nd"
    assert read(tmp_path, max_lines=4) == "a\nb\nc\nd"


def test_only_a_new_line_ends_a_line(tmp_path: Path):
    (tmp_path / "big.txt").write_text("a\x0cb\u2028c\nd\n", encoding="utf-8")

    assert read(tmp_path, start_line=2) == "d\n"


def test_a_start_line_past_the_end_is_a_tool_error_naming_the_line_count(
    tmp_path: Path,
):
    (tmp_path / "big.txt").write_text(numbered_rows(3))

    with pytest.raises(ToolError, match=r"start_line 4 is past the end.*3 lines"):
        read(tmp_path, start_line=4)


def test_a_start_line_past_the_end_of_an_empty_file_is_a_tool_error(tmp_path: Path):
    (tmp_path / "big.txt").write_text("")

    with pytest.raises(ToolError, match="has 1 lines"):
        read(tmp_path, start_line=2)


@pytest.mark.parametrize("arguments", [{"start_line": 0}, {"max_lines": 0}])
def test_a_start_line_or_line_count_below_one_is_invalid(
    tmp_path: Path, arguments: dict[str, int]
):
    (tmp_path / "big.txt").write_text("a\n")

    with pytest.raises(ValidationError):
        read(tmp_path, **arguments)


def test_a_line_longer_than_the_limit_is_cut_by_characters_and_points_to_bash(
    tmp_path: Path,
):
    (tmp_path / "big.txt").write_text("first\n" + "y" * 50_000 + "\nlast\n")

    first = read(tmp_path, max_lines=1)
    huge = read(tmp_path, start_line=2)
    last = read(tmp_path, start_line=3)

    assert first == "first\n[lines 1 to 1 of 3; go on with start_line=2]"
    assert huge.startswith("yyyy")
    assert len(huge) <= RESULT_LIMIT
    assert "line 2 has 50,000 characters" in huge
    assert "bash" in huge
    assert huge.endswith("go on with start_line=3]")
    assert last == "last\n"


def test_a_huge_last_line_has_nothing_to_go_on_with(tmp_path: Path):
    (tmp_path / "big.txt").write_text("y" * 50_000)

    part = read(tmp_path)

    assert len(part) <= RESULT_LIMIT
    assert "bash" in part
    assert "go on" not in part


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
