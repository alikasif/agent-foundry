import sys
from pathlib import Path

import pytest

from mini_harness.workspace.paths import OutsideWorkspaceError, Workspace


def test_resolve_finds_a_path_inside(tmp_path: Path):
    (tmp_path / "notes.txt").write_text("hi")

    assert (
        Workspace(tmp_path).resolve("notes.txt") == (tmp_path / "notes.txt").resolve()
    )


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


on_windows_only = pytest.mark.skipif(
    sys.platform != "win32", reason="drives and network paths exist only on Windows"
)


@pytest.mark.parametrize(
    "path",
    [
        "/workspace/x",
        pytest.param(r"\\server\share\x", marks=on_windows_only, id="unc"),
        pytest.param(r"\\.\pipe\x", marks=on_windows_only, id="pipe"),
        pytest.param(r"C:\x", marks=on_windows_only, id="drive"),
        pytest.param("C:x", marks=on_windows_only, id="drive-relative"),
        pytest.param("\\x", marks=on_windows_only, id="root-relative"),
    ],
)
def test_resolve_refuses_a_path_with_a_drive_or_root_before_resolving(
    path: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    workspace = Workspace(tmp_path)

    def must_not_resolve(self: Path, strict: bool = False) -> Path:
        pytest.fail("the path was resolved before it was refused")

    # Resolving a network path makes Windows contact that server.
    monkeypatch.setattr(Path, "resolve", must_not_resolve)

    with pytest.raises(OutsideWorkspaceError, match="relative to the workspace"):
        workspace.resolve(path)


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
