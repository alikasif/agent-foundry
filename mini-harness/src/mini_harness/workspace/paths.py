import os
from pathlib import Path


class OutsideWorkspaceError(OSError):
    """A path points outside the workspace folder."""


class GitFolderError(OutsideWorkspaceError):
    """A path leads into a `.git` folder, which the agent must not touch."""


class Workspace:
    """The folder the agent may work in."""

    def __init__(self, root: Path) -> None:
        self.root = root.resolve()

    def resolve(self, path: str) -> Path:
        """Return the real location of `path`, following symlinks.

        Raises OutsideWorkspaceError if the path has a drive or root, or if that
        location is not inside the workspace, GitFolderError if the path, as given
        or once resolved, has a `.git` part, and OSError if the path holds a null
        character (no file can have one).
        """
        if "\0" in path:
            raise OSError("path contains a null character")
        # Checked before resolving: on Windows, resolving a network path such as
        # \\server\share contacts that server.
        if Path(path).anchor:
            raise OutsideWorkspaceError("use a path relative to the workspace")
        resolved = (self.root / path).resolve()
        if not resolved.is_relative_to(self.root):
            raise OutsideWorkspaceError("outside the workspace")
        # Both forms are checked: a `.git` that is a link elsewhere in the
        # workspace resolves to a path with no `.git` part.
        if has_git_part(Path(path)) or has_git_part(resolved.relative_to(self.root)):
            raise GitFolderError(".git is off limits")
        return resolved


def has_git_part(path: Path) -> bool:
    return any(is_git_name(part) for part in path.parts)


def is_git_name(part: str) -> bool:
    """Whether Windows would treat this name as `.git`, on any platform.

    Windows drops trailing dots and spaces and a `:stream` suffix, and ignores case.
    """
    return part.split(":")[0].rstrip(". ").casefold() == ".git"


def find_git(root: Path) -> Path | None:
    """Return the first `.git` (folder or pointer file) under `root`, or None.

    Links and junctions are not followed, so a repository outside is not found.
    A folder that cannot be read raises OSError: it must not pass as clean.
    """
    for folder, folder_names, file_names in os.walk(root, onerror=raise_error):
        for name in (*folder_names, *file_names):
            if is_git_name(name):
                return Path(folder, name)
        # os.walk follows junctions on Windows, so they are dropped here.
        folder_names[:] = [
            name for name in folder_names if not is_link(Path(folder, name))
        ]
    return None


def is_link(path: Path) -> bool:
    return path.is_symlink() or path.is_junction()


def raise_error(error: OSError) -> None:
    raise error
