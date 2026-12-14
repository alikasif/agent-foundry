import sys
from pathlib import Path

import pytest

from mini_harness.workspace.paths import OutsideWorkspaceError, Workspace


def test_resolve_finds_a_path_inside(tmp_path: Path):
    (tmp_path / "notes.txt").write_text("hi")

    assert (
        Workspace(tmp_path).resolve("notes.txt") == (tmp_path / "notes.txt").resolve()
    )


def test_resolve_allows_an_absolute_path_inside(tmp_path: Path):
    inside = tmp_path / "notes.txt"

    assert Workspace(tmp_path).resolve(str(inside)) == inside.resolve()


def test_resolve_rejects_a_path_that_climbs_out(tmp_path: Path):
    workspace = tmp_path / "workspace"
    workspace.mkdir()

    with pytest.raises(OutsideWorkspaceError):
        Workspace(workspace).resolve("../x")


def test_resolve_rejects_an_absolute_path_outside(tmp_path: Path):
    workspace = tmp_path / "workspace"
    workspace.mkdir()

    with pytest.raises(OutsideWorkspaceError):
        Workspace(workspace).resolve(str(tmp_path / "x"))


def test_resolve_rejects_a_symlink_pointing_outside(tmp_path: Path):
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    try:
        (workspace / "link").symlink_to(outside, target_is_directory=True)
    except OSError:
        pytest.skip("this system does not allow creating symlinks")

    with pytest.raises(OutsideWorkspaceError):
        Workspace(workspace).resolve("link/secret.txt")


def test_error_does_not_leak_the_host_path(tmp_path: Path):
    workspace = tmp_path / "workspace"
    workspace.mkdir()

    with pytest.raises(OutsideWorkspaceError) as error:
        Workspace(workspace).resolve("../x")

    assert str(tmp_path) not in str(error.value)


@pytest.mark.skipif(sys.platform != "win32", reason="junctions exist only on Windows")
def test_resolve_rejects_a_junction_pointing_outside(tmp_path: Path):
    import _winapi  # Windows only; a junction needs no special rights

    workspace = tmp_path / "workspace"
    workspace.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    _winapi.CreateJunction(str(outside), str(workspace / "link"))

    with pytest.raises(OutsideWorkspaceError):
        Workspace(workspace).resolve("link/secret.txt")


def test_resolve_rejects_a_null_character(tmp_path: Path):
    with pytest.raises(OSError, match="null"):
        Workspace(tmp_path).resolve("a\0b")
