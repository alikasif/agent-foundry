import sys
from pathlib import Path

import pytest

from mini_harness.workspace.outputs import (
    OutputsStartError,
    OutputStore,
    saved_outputs,
)
from mini_harness.workspace.paths import Workspace
from tests.junctions import make_folder_link

OUTPUTS = ".mini-harness/outputs"


def outside_folder(tmp_path: Path) -> Path:
    """A folder next to the workspace, with a file that must never be touched."""
    folder = tmp_path / "outside"
    folder.mkdir()
    (folder / "precious.txt").write_text("keep me")
    return folder


def workspace_in(tmp_path: Path) -> Workspace:
    root = tmp_path / "workspace"
    root.mkdir()
    return Workspace(root)


def link_file(link: Path, target: Path) -> None:
    try:
        link.symlink_to(target)
    except OSError:
        pytest.skip("symlinks need extra rights on Windows")


# --- OutputStore ---


def test_a_text_is_saved_byte_for_byte_in_a_numbered_file(tmp_path: Path):
    workspace = workspace_in(tmp_path)
    store = OutputStore(workspace)
    text = "one\r\ntwo é\n中\nno final newline"

    path = store.save(text)

    assert path == ".mini-harness/outputs/1.txt"
    assert (workspace.root / path).read_bytes() == text.encode("utf-8")


def test_each_save_has_the_next_number(tmp_path: Path):
    workspace = workspace_in(tmp_path)
    store = OutputStore(workspace)

    paths = [store.save("a"), store.save("b"), store.save("c")]

    assert paths == [f"{OUTPUTS}/{number}.txt" for number in (1, 2, 3)]
    assert (workspace.root / paths[1]).read_text() == "b"


def test_a_planted_file_is_not_overwritten_and_the_next_save_works(tmp_path: Path):
    workspace = workspace_in(tmp_path)
    planted = workspace.root / OUTPUTS / "1.txt"
    planted.parent.mkdir(parents=True)
    planted.write_text("not ours")
    store = OutputStore(workspace)

    with pytest.raises(OSError):
        store.save("new")

    assert planted.read_text() == "not ours"
    assert store.save("newer") == f"{OUTPUTS}/2.txt"


def test_a_planted_link_to_a_file_is_not_written_through(tmp_path: Path):
    workspace = workspace_in(tmp_path)
    victim = outside_folder(tmp_path) / "precious.txt"
    (workspace.root / OUTPUTS).mkdir(parents=True)
    link_file(workspace.root / OUTPUTS / "1.txt", victim)

    with pytest.raises(OSError):
        OutputStore(workspace).save("new")

    assert victim.read_text() == "keep me"


def test_a_planted_link_to_a_missing_file_inside_is_not_written_through(
    tmp_path: Path,
):
    workspace = workspace_in(tmp_path)
    (workspace.root / OUTPUTS).mkdir(parents=True)
    link_file(workspace.root / OUTPUTS / "1.txt", workspace.root / "elsewhere.txt")

    with pytest.raises(OSError):
        OutputStore(workspace).save("new")

    assert not (workspace.root / "elsewhere.txt").exists()


def test_an_outputs_folder_that_links_outside_is_refused(tmp_path: Path):
    workspace = workspace_in(tmp_path)
    outside = outside_folder(tmp_path)
    (workspace.root / ".mini-harness").mkdir()
    make_folder_link(workspace.root / OUTPUTS, outside)

    with pytest.raises(OSError):
        OutputStore(workspace).save("new")

    assert [path.name for path in outside.iterdir()] == ["precious.txt"]


def test_a_mini_harness_folder_that_links_outside_is_refused(tmp_path: Path):
    workspace = workspace_in(tmp_path)
    outside = outside_folder(tmp_path)
    make_folder_link(workspace.root / ".mini-harness", outside)

    with pytest.raises(OSError):
        OutputStore(workspace).save("new")

    assert [path.name for path in outside.iterdir()] == ["precious.txt"]


def test_an_outputs_folder_that_links_to_another_workspace_folder_is_refused(
    tmp_path: Path,
):
    workspace = workspace_in(tmp_path)
    (workspace.root / "docs").mkdir()
    (workspace.root / ".mini-harness").mkdir()
    make_folder_link(workspace.root / OUTPUTS, workspace.root / "docs")

    with pytest.raises(OSError):
        OutputStore(workspace).save("new")

    assert list((workspace.root / "docs").iterdir()) == []


def test_a_file_where_the_mini_harness_folder_should_be_is_refused(tmp_path: Path):
    workspace = workspace_in(tmp_path)
    (workspace.root / ".mini-harness").write_text("not a folder")

    with pytest.raises(OSError):
        OutputStore(workspace).save("new")

    assert (workspace.root / ".mini-harness").read_text() == "not a folder"


# --- saved_outputs ---


def test_the_files_and_the_empty_mini_harness_folder_are_removed_at_exit(
    tmp_path: Path,
):
    workspace = workspace_in(tmp_path)
    (workspace.root / "notes.txt").write_text("mine")

    with saved_outputs(workspace) as store:
        path = store.save("long text")
        assert (workspace.root / path).read_text() == "long text"

    assert [entry.name for entry in workspace.root.iterdir()] == ["notes.txt"]


def test_nothing_is_created_when_nothing_is_saved(tmp_path: Path):
    workspace = workspace_in(tmp_path)

    with saved_outputs(workspace):
        pass

    assert list(workspace.root.iterdir()) == []


def test_leftovers_of_a_crash_are_removed_at_start_up(tmp_path: Path):
    workspace = workspace_in(tmp_path)
    leftovers = workspace.root / OUTPUTS
    (leftovers / "nested").mkdir(parents=True)
    (leftovers / "7.txt").write_text("old")
    (leftovers / "nested" / "8.txt").write_text("older")

    with saved_outputs(workspace) as store:
        assert not leftovers.exists()
        assert store.save("new") == f"{OUTPUTS}/1.txt"


def test_numbering_starts_at_1_in_every_run(tmp_path: Path):
    workspace = workspace_in(tmp_path)

    with saved_outputs(workspace) as store:
        store.save("a")
        store.save("b")
    with saved_outputs(workspace) as store:
        assert store.save("c") == f"{OUTPUTS}/1.txt"


def test_other_files_in_the_mini_harness_folder_stay(tmp_path: Path):
    workspace = workspace_in(tmp_path)
    folder = workspace.root / ".mini-harness"
    (folder / "outputs").mkdir(parents=True)
    (folder / "outputs" / "7.txt").write_text("old")
    (folder / "config.json").write_text("{}")

    with saved_outputs(workspace) as store:
        store.save("new")

    assert [entry.name for entry in folder.iterdir()] == ["config.json"]
    assert (folder / "config.json").read_text() == "{}"


def test_a_link_inside_the_outputs_is_removed_without_deleting_what_it_points_to(
    tmp_path: Path,
):
    workspace = workspace_in(tmp_path)
    outside = outside_folder(tmp_path)
    (workspace.root / OUTPUTS).mkdir(parents=True)
    make_folder_link(workspace.root / OUTPUTS / "trap", outside)

    with saved_outputs(workspace):
        pass

    assert (outside / "precious.txt").read_text() == "keep me"
    assert not (workspace.root / ".mini-harness").exists()


@pytest.mark.parametrize("folder", [".mini-harness", OUTPUTS])
def test_a_link_at_start_up_is_a_start_error_and_nothing_is_removed(
    tmp_path: Path, folder: str
):
    workspace = workspace_in(tmp_path)
    outside = outside_folder(tmp_path)
    (workspace.root / folder).parent.mkdir(parents=True, exist_ok=True)
    make_folder_link(workspace.root / folder, outside)

    with (
        pytest.raises(OutputsStartError, match=r"\.mini-harness"),
        saved_outputs(workspace),
    ):
        pytest.fail("the body must not run")

    assert (outside / "precious.txt").read_text() == "keep me"


def test_a_file_in_place_of_the_outputs_folder_is_a_start_error(tmp_path: Path):
    workspace = workspace_in(tmp_path)
    (workspace.root / ".mini-harness").mkdir()
    (workspace.root / OUTPUTS).write_text("not a folder")

    with pytest.raises(OutputsStartError), saved_outputs(workspace):
        pytest.fail("the body must not run")

    assert (workspace.root / OUTPUTS).read_text() == "not a folder"


@pytest.mark.parametrize("folder", [".mini-harness", OUTPUTS])
def test_a_link_to_itself_at_start_up_is_a_start_error(tmp_path: Path, folder: str):
    workspace = workspace_in(tmp_path)
    (workspace.root / folder).parent.mkdir(parents=True, exist_ok=True)
    link_file(workspace.root / folder, workspace.root / folder)

    with pytest.raises(OutputsStartError), saved_outputs(workspace):
        pytest.fail("the body must not run")


@pytest.mark.skipif(
    sys.platform == "win32", reason="Windows reports a path under a file as missing"
)
def test_a_file_in_place_of_the_mini_harness_folder_is_a_start_error(tmp_path: Path):
    workspace = workspace_in(tmp_path)
    (workspace.root / ".mini-harness").write_text("not a folder")

    with pytest.raises(OutputsStartError), saved_outputs(workspace):
        pytest.fail("the body must not run")

    assert (workspace.root / ".mini-harness").read_text() == "not a folder"


def replace_outputs_with_a_link(workspace: Workspace, outside: Path) -> None:
    """What code in the container could do during the session."""
    (workspace.root / OUTPUTS / "1.txt").unlink()
    (workspace.root / OUTPUTS).rmdir()
    make_folder_link(workspace.root / OUTPUTS, outside)


def test_a_link_made_during_the_session_is_not_followed_and_only_warns_at_exit(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
):
    workspace = workspace_in(tmp_path)
    outside = outside_folder(tmp_path)

    with saved_outputs(workspace) as store:
        store.save("text")
        replace_outputs_with_a_link(workspace, outside)

    assert (outside / "precious.txt").read_text() == "keep me"
    assert OUTPUTS in capsys.readouterr().err


def test_a_failed_clean_up_does_not_hide_the_error_that_ended_the_session(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
):
    workspace = workspace_in(tmp_path)
    outside = outside_folder(tmp_path)

    with (
        pytest.raises(KeyError, match="the real error"),
        saved_outputs(workspace) as store,
    ):
        store.save("text")
        replace_outputs_with_a_link(workspace, outside)
        raise KeyError("the real error")

    assert (outside / "precious.txt").read_text() == "keep me"
    assert OUTPUTS in capsys.readouterr().err
