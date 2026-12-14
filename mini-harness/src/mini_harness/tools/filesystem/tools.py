from langchain_core.tools import BaseTool, tool

from mini_harness.tools.errors import ToolError, file_errors
from mini_harness.workspace.paths import Workspace


def filesystem_tools(workspace: Workspace) -> list[BaseTool]:
    @tool
    def read_file(path: str) -> str:
        """Read a text file. The path is relative to the workspace."""
        with file_errors(path):
            target = workspace.resolve(path)
            if target.is_dir():
                raise ToolError(f"{path}: is a folder, use list_files")
            return target.read_text(encoding="utf-8")

    @tool
    def write_file(path: str, content: str) -> str:
        """Create a file, or replace it completely. Missing folders are created.

        The path is relative to the workspace. To change part of an existing file,
        use edit_file instead.
        """
        text = content.replace("\r\n", "\n")
        with file_errors(path):
            # Encode before touching the file, so text that can't be encoded fails
            # while the old file is still intact.
            data = text.encode("utf-8")
            target = workspace.resolve(path)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        return f"Wrote {len(text.splitlines())} lines to {path}"

    @tool
    def list_files(path: str = ".") -> str:
        """List the files in a folder, one per line; folders end in /.

        The path is relative to the workspace.
        """
        with file_errors(path):
            target = workspace.resolve(path)
            names = [
                entry.name + ("/" if entry.is_dir() else "")
                for entry in target.iterdir()
            ]
        return "\n".join(sorted(names)) or "(empty folder)"

    return [read_file, write_file, list_files]
