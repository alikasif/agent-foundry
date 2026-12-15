from pathlib import Path

import pytest

from mini_harness.tools.errors import ToolError
from mini_harness.tools.file_edit.tool import edit_file_tool, replace_once
from mini_harness.workspace.paths import Workspace


def edit(folder: Path, path: str, old_text: str, new_text: str) -> str:
    tool = edit_file_tool(Workspace(folder))
    return tool.invoke({"path": path, "old_text": old_text, "new_text": new_text})


def test_edit_replaces_single_match(tmp_path: Path):
    (tmp_path / "notes.md").write_text("- one\n- two\n- three\n", encoding="utf-8")

    result = edit(tmp_path, "notes.md", "- two", "- 2")

    assert result == "Edited notes.md"
    assert (tmp_path / "notes.md").read_text(
        encoding="utf-8"
    ) == "- one\n- 2\n- three\n"


@pytest.mark.parametrize("old_text, count", [("missing", 0), ("a", 2)])
def test_edit_needs_exactly_one_match(tmp_path: Path, old_text: str, count: int):
    (tmp_path / "f.txt").write_bytes(b"a b a")

    with pytest.raises(ToolError, match=f"f.txt.*{count} matches") as error:
        edit(tmp_path, "f.txt", old_text, "x")

    assert (tmp_path / "f.txt").read_bytes() == b"a b a"
    assert str(tmp_path) not in str(error.value)


def test_edit_rejects_empty_old_text(tmp_path: Path):
    (tmp_path / "f.txt").write_bytes(b"abc")

    with pytest.raises(ToolError, match="empty"):
        edit(tmp_path, "f.txt", "", "x")

    assert (tmp_path / "f.txt").read_bytes() == b"abc"


def test_edit_keeps_windows_newlines(tmp_path: Path):
    (tmp_path / "f.txt").write_bytes(b"one\r\ntwo\r\nthree\r\n")

    edit(tmp_path, "f.txt", "one\ntwo", "1\n2\n2b")

    assert (tmp_path / "f.txt").read_bytes() == b"1\r\n2\r\n2b\r\nthree\r\n"


def test_edit_accepts_windows_newlines_from_the_model(tmp_path: Path):
    (tmp_path / "f.txt").write_bytes(b"one\r\ntwo\r\n")

    edit(tmp_path, "f.txt", "one\r\ntwo", "1\r\n2")

    assert (tmp_path / "f.txt").read_bytes() == b"1\r\n2\r\n"


def test_edit_leaves_other_lines_alone(tmp_path: Path):
    (tmp_path / "f.txt").write_bytes(b"unix\nwindows\r\nchange me\nlast\r\n")

    edit(tmp_path, "f.txt", "change me", "changed")

    assert (tmp_path / "f.txt").read_bytes() == b"unix\nwindows\r\nchanged\nlast\r\n"


def test_edit_missing_file_is_a_tool_error(tmp_path: Path):
    with pytest.raises(ToolError, match="nothing.txt"):
        edit(tmp_path, "nothing.txt", "a", "b")


def test_edit_outside_the_workspace_is_a_tool_error(tmp_path: Path):
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    (tmp_path / "secret.txt").write_text("secret")

    with pytest.raises(ToolError, match="secret.txt"):
        edit(workspace, "../secret.txt", "secret", "public")

    assert (tmp_path / "secret.txt").read_text() == "secret"


def test_edit_that_cannot_be_encoded_leaves_the_file_unchanged(tmp_path: Path):
    (tmp_path / "f.txt").write_bytes(b"abc")

    with pytest.raises(ToolError, match="f.txt"):
        edit(tmp_path, "f.txt", "b", "\ud800")

    assert (tmp_path / "f.txt").read_bytes() == b"abc"


def test_edit_a_folder_is_a_tool_error(tmp_path: Path):
    (tmp_path / "docs").mkdir()

    with pytest.raises(ToolError, match="docs: is a folder, not a file; list_files"):
        edit(tmp_path, "docs", "a", "b")


def test_replace_once_returns_the_new_text():
    assert replace_once("a-b-c", "b", "X") == "a-X-c"


def test_replace_once_refuses_overlapping_matches():
    text = "}\n}\n}\n"

    with pytest.raises(ToolError, match="2 matches"):
        replace_once(text, "}\n}\n", "X")


def test_editing_the_git_folder_is_refused_and_the_model_is_told_so(tmp_path: Path):
    (tmp_path / ".git").mkdir()
    (tmp_path / ".git" / "config").write_text("original")

    with pytest.raises(ToolError, match=r"\.git is off limits"):
        edit(tmp_path, ".git/config", "original", "changed")

    assert (tmp_path / ".git" / "config").read_text() == "original"
