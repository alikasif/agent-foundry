from pathlib import Path


class OutsideWorkspaceError(OSError):
    """A path points outside the workspace folder."""


class Workspace:
    """The folder the agent may work in."""

    def __init__(self, root: Path) -> None:
        self.root = root.resolve()

    def resolve(self, path: str) -> Path:
        """Return the real location of `path`, following symlinks.

        Raises OutsideWorkspaceError if the path has a drive or root, or if that
        location is not inside the workspace, and OSError if the path holds a null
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
        return resolved
