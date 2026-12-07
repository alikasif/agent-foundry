"""What the screen says about memory: one harness line each, never a panel.

The text of a note is the agent's, and may come from a web page: it goes through
``say``, which escapes it and prints it as ``Text``, never as markup. It is one
line (whitespace folded), so it cannot start a line of its own.
"""

from collections import defaultdict, deque

from rich.console import Console

from harness.agent.session import Step
from harness.chat.render import say

NOTE_CHARS = 300  # of a note on screen: all of it, as a note is at most that long
_TOOLS = {"remember", "recall", "update", "forget"}


def _short(text: object, limit: int) -> str:
    line = " ".join(str(text).split())
    return line if len(line) <= limit else line[: limit - 3] + "..."


def _id(value: object) -> str:
    return f"#{value}" if isinstance(value, int) else "#?"


class MemoryLines:
    """Prints the lines of the memory steps of one chat.

    A tool's call and its result come as two steps; whether it worked, and the text
    as it was kept (redacted, one line), are in the result. The scope is only in the
    call, so the calls wait here. The whole note is shown, never a cut of it: a
    bad tail must not stay hidden.
    """

    def __init__(self, console: Console) -> None:
        self._console = console
        self._calls: defaultdict[str, deque[dict]] = defaultdict(deque)

    def reset(self) -> None:
        """Forget the calls that never got a result (a turn was interrupted)."""
        self._calls.clear()

    def show(self, step: Step) -> bool:
        """Print what ``step`` says about memory; False if it is not about it."""
        if step.kind == "memory":
            self._injected(step.data)
        elif step.name not in _TOOLS:
            return False
        elif step.kind == "tool_call":
            self._calls[step.name].append(step.data)
        elif step.kind == "tool_result":
            calls = self._calls[step.name]
            self._result(step.name, calls.popleft() if calls else {}, step.data)
        else:
            return False
        return True

    def _say(self, message: str) -> None:
        say(self._console, message)

    def _injected(self, data: dict) -> None:
        if data.get("error"):
            self._say(f"memory failed: {_short(data['error'], 200)}")
        elif isinstance(ids := data.get("ids"), list) and ids:
            shown = ", ".join(_id(note_id) for note_id in ids)
            self._say(f"using notes {shown} from earlier chats")

    def _result(self, name: str, args: dict, data: dict) -> None:
        text = _short(data.get("text", ""), NOTE_CHARS)
        if data.get("error"):
            self._say(f"memory failed: {_short(data['error'], 200)}")
        elif name == "remember" and isinstance(similar := data.get("similar"), dict):
            alike = _short(similar.get("text", ""), NOTE_CHARS)
            self._say(f"not saved: similar to {_id(similar.get('id'))} ({alike})")
        elif name == "remember" and "id" in data:
            scope = "global" if args.get("scope") == "global" else "project"
            self._say(f"remembered {_id(data['id'])} ({scope}): {text}")
        elif name == "update" and data.get("updated"):
            self._say(f"updated {_id(data.get('id'))}: {text}")
        elif name == "forget" and data.get("forgotten"):
            self._say(f"forgot {_id(data.get('id'))}")
