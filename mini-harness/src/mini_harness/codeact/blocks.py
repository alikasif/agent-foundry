import re
from collections.abc import Iterator
from dataclasses import dataclass

from mini_harness.codeact.observation import EXECUTION_OPEN

FENCE = re.compile(r"^(\s*)(`{3,}|~{3,})(.*)$")
RUN_WORD = "run"
MAX_EXTRA_INDENT = 3  # a closing fence may be indented this much more
DEFAULT_TIMEOUT = 60  # seconds a block may run, unless its fence says `timeout=N`
MAX_TIMEOUT = 600
LANGUAGES = ("python", "bash", "awk")
NOT_MARKED = (
    "the block was not run because it isn't marked run; "
    "send it again marked run, or give the final answer"
)
EMPTY_REPLY = "your reply was empty; write a block marked run, or give the final answer"
TIMEOUT_VALUE = re.compile(r"[0-9]{1,3}")  # short, so int() never sees a huge number


@dataclass(frozen=True)
class Block:
    """Code the model asked to run. `problem` is set when it must not be run."""

    language: str
    code: str
    timeout: int = DEFAULT_TIMEOUT
    problem: str | None = None


@dataclass(frozen=True)
class Fence:
    indent: int
    marker: str  # the fence characters: three or more backticks or tildes
    info: str  # what follows them, such as "python run"


@dataclass(frozen=True)
class Fenced:
    """A fence with the lines inside it."""

    fence: Fence
    body: list[str]
    closed: bool
    end: int  # the index of the line after the closing fence

    @property
    def code(self) -> str:
        """The lines inside the fence, with the fence's indent removed."""
        return "\n".join(remove_indent(line, self.fence.indent) for line in self.body)


def find_blocks(reply: str) -> list[Block]:
    """The blocks in a reply whose fence is marked `run`, in order.

    Anything inside another fence, such as a markdown example, is skipped, however
    it looks. A block with a problem is returned too, so the model can be told.
    Reading stops at a line that starts a result, which the model has invented.
    """
    blocks = [block_from(found) for found in fenced_blocks(split_lines(reply))]
    return [block for block in blocks if block is not None]


def is_empty(reply: str) -> bool:
    """Whether a reply says nothing: no text, or it starts with an invented result."""
    text = reply.lstrip()
    return not text or text.startswith(EXECUTION_OPEN)


def unmarked_ending(reply: str) -> Block | None:
    """A refused block, if the reply ends with a python, bash or awk block that is
    not marked `run`: its closing fence is the last non-blank line.

    A model that forgot the marker ends its reply like this, as if it had run the
    code. An unmarked block further up, or in another language, is an example.
    """
    lines = split_lines(reply.rstrip())
    found = list(fenced_blocks(lines))
    if not found:
        return None
    last = found[-1]
    if last.closed and last.end == len(lines) and unmarked(last.fence):
        return Block(last.fence.info.split()[0], last.code, problem=NOT_MARKED)
    return None


def split_lines(text: str) -> list[str]:
    # Not splitlines(): it also splits on characters that can be part of the code.
    return re.split(r"\r?\n", text)


def fenced_blocks(lines: list[str]) -> Iterator[Fenced]:
    """Each fence in the lines, with its body. Reading stops at an invented result."""
    position = 0
    while position < len(lines):
        line = lines[position]
        position += 1
        if line.lstrip().startswith(EXECUTION_OPEN):
            return
        fence = opening_fence(line)
        if fence is None:
            continue
        body, closed = read_body(lines[position:], fence)
        position += len(body) + closed
        yield Fenced(fence, body, closed, position)


def unmarked(fence: Fence) -> bool:
    """Whether the fence opens code in a language the model can run, and is not
    marked run: `run` is not its second word, as `find_blocks` needs."""
    words = fence.info.split()
    return bool(words) and words[0] in LANGUAGES and words[1:2] != [RUN_WORD]


def opening_fence(line: str) -> Fence | None:
    match = FENCE.match(line)
    if match is None:
        return None
    indent, marker, info = match.groups()
    if marker[0] == "`" and "`" in info:
        return None  # a fence written on one line, such as ```python run```
    return Fence(len(indent), marker, info.strip())


def read_body(lines: list[str], fence: Fence) -> tuple[list[str], bool]:
    """Take lines up to the closing fence. Also say whether there was one."""
    body = []
    for line in lines:
        if closes(line, fence):
            return body, True
        body.append(line)
    return body, False


def closes(line: str, fence: Fence) -> bool:
    """A closing fence repeats the opening character, at least as many times.

    It may not be indented much more than the opening one, or an indented fence
    line inside the code, such as in a string, would end the block.
    """
    text = line.strip()
    indent = len(line) - len(line.lstrip())
    return (
        indent <= fence.indent + MAX_EXTRA_INDENT
        and len(text) >= len(fence.marker)
        and text == fence.marker[0] * len(text)
    )


def block_from(found: Fenced) -> Block | None:
    """The block to run, or None when the fence is not marked `run`."""
    words = found.fence.info.split()
    if len(words) < 2 or words[1] != RUN_WORD:
        return None
    language, options = words[0], words[2:]
    timeout, problem = read_options(options)
    if problem is None and not found.closed:
        problem = "the block was not closed, so it was not run"
    return Block(language, found.code, timeout, problem)


def read_options(options: list[str]) -> tuple[int, str | None]:
    """The time limit the options ask for, or what is wrong with them."""
    timeout = DEFAULT_TIMEOUT
    for option in options:
        name, _, value = option.partition("=")
        if name != "timeout":
            return timeout, f"unknown option {option!r}, so the block was not run"
        if not TIMEOUT_VALUE.fullmatch(value) or not 1 <= int(value) <= MAX_TIMEOUT:
            return timeout, (
                f"{option!r} is not a whole number of seconds from 1 to "
                f"{MAX_TIMEOUT}, so the block was not run"
            )
        timeout = int(value)
    return timeout, None


def remove_indent(line: str, indent: int) -> str:
    """Remove up to `indent` leading spaces or tabs, never any code."""
    leading = len(line) - len(line.lstrip())
    return line[min(leading, indent) :]
