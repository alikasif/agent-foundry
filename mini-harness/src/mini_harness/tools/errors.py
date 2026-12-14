from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path


class ToolError(Exception):
    """A failure the model should see, so it can try something else."""


@contextmanager
def file_errors(path: str) -> Iterator[None]:
    """Turn file failures into ToolErrors that name `path`, not the host path."""
    try:
        yield
    except UnicodeDecodeError as error:
        raise ToolError(f"{path}: not a UTF-8 text file") from error
    except UnicodeEncodeError as error:
        raise ToolError(f"{path}: text cannot be encoded as UTF-8") from error
    except OSError as error:
        reason = error.strerror or str(error)
        raise ToolError(f"{path}: {reason}") from error


def refuse_folder(target: Path, path: str) -> None:
    """Raise a ToolError if `target` is a folder (Windows says "Permission denied")."""
    if target.is_dir():
        raise ToolError(
            f"{path}: is a folder, not a file; list_files shows what is in it"
        )
