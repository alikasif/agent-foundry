from langchain_core.tools import BaseTool, tool

from mini_harness.tools.errors import ToolError, file_errors, refuse_folder
from mini_harness.workspace.paths import Workspace


def edit_file_tool(workspace: Workspace) -> BaseTool:
    @tool
    def edit_file(path: str, old_text: str, new_text: str) -> str:
        """Replace one piece of text in an existing file.

        old_text must match exactly once; if it appears more than once, include
        more of the lines around it. The path is relative to the workspace.
        """
        with file_errors(path):
            target = workspace.resolve(path)
            refuse_folder(target, path)
            # Bytes, not read_text, so line endings are not translated.
            text = target.read_bytes().decode("utf-8")
            try:
                updated = replace_once(text, old_text, new_text)
            except ToolError as error:
                raise ToolError(f"{path}: {error}") from error
            target.write_bytes(updated.encode("utf-8"))
        return f"Edited {path}"

    return edit_file


def replace_once(text: str, old: str, new: str) -> str:
    """Replace the one place `old` appears in `text`.

    `old` and `new` are written with the file's own line ending, so a model that
    sends "\\n" still matches a file that uses "\\r\\n". Raises ToolError if `old`
    is empty or does not appear exactly once.
    """
    if not old:
        raise ToolError("old_text is empty")
    line_ending = "\r\n" if "\r\n" in text else "\n"
    old = with_line_ending(old, line_ending)
    new = with_line_ending(new, line_ending)
    starts = [i for i in range(len(text)) if text.startswith(old, i)]
    if len(starts) != 1:
        raise ToolError(f"found {len(starts)} matches, need exactly 1")
    start = starts[0]
    return text[:start] + new + text[start + len(old) :]


def with_line_ending(text: str, line_ending: str) -> str:
    return text.replace("\r\n", "\n").replace("\n", line_ending)
