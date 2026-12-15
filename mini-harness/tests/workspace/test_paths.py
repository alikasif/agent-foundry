import os
import sys
from pathlib import Path

import pytest

from mini_harness.workspace.paths import (
    GitFolderError,
    OutsideWorkspaceError,
    Workspace,
    find_git,
)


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


@pytest.mark.parametrize(
    "path", [".git", ".git/config", ".GIT/hooks/x", "sub/.git/x", "a/../.Git/config"]
)
def test_resolve_refuses_a_git_folder(path: str, tmp_path: Path):
    with pytest.raises(GitFolderError, match=r"\.git is off limits"):
        Workspace(tmp_path).resolve(path)


@pytest.mark.parametrize(
    "path", [".git.", ".git ", ".git::$DATA", "new/.git./config", ".Git. . "]
)
def test_resolve_refuses_windows_spellings_of_git_even_when_there_is_no_git(
    path: str, tmp_path: Path
):
    """Windows ignores the trailing dots and spaces and the stream name, so these
    would create a real `.git`. With no `.git` yet, resolve() returns the name as
    given, so only the check on the given path catches them."""
    with pytest.raises(GitFolderError):
        Workspace(tmp_path).resolve(path)


@pytest.mark.parametrize(
    "path", [".gitignore", "x.git", "sub/.github/x", "my.git/x", "...x"]
)
def test_resolve_allows_names_that_only_look_like_git(path: str, tmp_path: Path):
    assert Workspace(tmp_path).resolve(path) == (tmp_path / path).resolve()


def test_resolve_refuses_a_symlink_that_leads_into_git(tmp_path: Path):
    (tmp_path / ".git").mkdir()
    try:
        (tmp_path / "link").symlink_to(tmp_path / ".git", target_is_directory=True)
    except OSError:
        pytest.skip("this system does not allow creating symlinks")

    with pytest.raises(GitFolderError):
        Workspace(tmp_path).resolve("link/config")


def test_resolve_refuses_a_git_that_is_itself_a_symlink(tmp_path: Path):
    (tmp_path / "elsewhere").mkdir()
    try:
        (tmp_path / ".git").symlink_to(tmp_path / "elsewhere", target_is_directory=True)
    except OSError:
        pytest.skip("this system does not allow creating symlinks")

    with pytest.raises(GitFolderError):
        Workspace(tmp_path).resolve(".git/config")


@pytest.mark.skipif(sys.platform != "win32", reason="junctions exist only on Windows")
def test_resolve_refuses_a_junction_that_leads_into_git(tmp_path: Path):
    import _winapi  # Windows only; a junction needs no special rights

    (tmp_path / ".git").mkdir()
    _winapi.CreateJunction(str(tmp_path / ".git"), str(tmp_path / "link"))

    with pytest.raises(GitFolderError):
        Workspace(tmp_path).resolve("link/config")


@pytest.mark.skipif(sys.platform != "win32", reason="junctions exist only on Windows")
def test_resolve_refuses_a_git_that_is_itself_a_junction(tmp_path: Path):
    import _winapi  # Windows only; a junction needs no special rights

    (tmp_path / "elsewhere").mkdir()
    _winapi.CreateJunction(str(tmp_path / "elsewhere"), str(tmp_path / ".git"))

    with pytest.raises(GitFolderError):
        Workspace(tmp_path).resolve(".git/config")


# --- finding a .git before the agent starts


def test_find_git_finds_a_top_level_folder(tmp_path: Path):
    (tmp_path / ".git").mkdir()

    assert find_git(tmp_path) == tmp_path / ".git"


def test_find_git_finds_a_nested_folder(tmp_path: Path):
    (tmp_path / "a" / "b" / ".git").mkdir(parents=True)

    assert find_git(tmp_path) == tmp_path / "a" / "b" / ".git"


def test_find_git_finds_a_pointer_file(tmp_path: Path):
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / ".git").write_text("gitdir: elsewhere")

    assert find_git(tmp_path) == tmp_path / "sub" / ".git"


def test_find_git_ignores_case(tmp_path: Path):
    (tmp_path / ".GIT").mkdir()

    assert find_git(tmp_path) is not None


def test_find_git_returns_none_for_a_clean_workspace(tmp_path: Path):
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "a.py").write_text("")

    assert find_git(tmp_path) is None


def test_find_git_ignores_names_that_only_look_like_git(tmp_path: Path):
    (tmp_path / ".gitignore").write_text("")
    (tmp_path / ".github").mkdir()
    (tmp_path / "x.git").mkdir()

    assert find_git(tmp_path) is None


def test_find_git_does_not_follow_a_symlink_to_a_repository_outside(tmp_path: Path):
    outside = tmp_path / "outside"
    (outside / ".git").mkdir(parents=True)
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    try:
        (workspace / "link").symlink_to(outside, target_is_directory=True)
    except OSError:
        pytest.skip("this system does not allow creating symlinks")

    assert find_git(workspace) is None


@pytest.mark.skipif(sys.platform != "win32", reason="junctions exist only on Windows")
def test_find_git_does_not_follow_a_junction_to_a_repository_outside(tmp_path: Path):
    import _winapi  # Windows only; a junction needs no special rights

    outside = tmp_path / "outside"
    (outside / ".git").mkdir(parents=True)
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    _winapi.CreateJunction(str(outside), str(workspace / "link"))

    assert find_git(workspace) is None


def test_find_git_fails_on_a_folder_it_cannot_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """A folder that was not checked must not pass as clean."""
    (tmp_path / "locked").mkdir()
    real_scandir = os.scandir

    def scandir(path):
        if Path(path).name == "locked":
            raise PermissionError("access denied")
        return real_scandir(path)

    monkeypatch.setattr(os, "scandir", scandir)

    with pytest.raises(PermissionError):
        find_git(tmp_path)
