import re
import sys
from typing import Any

from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.messages import AIMessage, ToolMessage, UsageMetadata
from langchain_core.outputs import ChatGenerationChunk, GenerationChunk

from mini_harness.karen.changes import Change
from mini_harness.karen.inspect import Inspection
from mini_harness.karen.report import Item, Report, is_go, is_proven, status_label
from mini_harness.router.choose import Choice
from mini_harness.sandbox.base import CodeResult

STEP_INDENT = " " * len("[step 1] ")
RUN_INDENT = " " * len("[run] ")
KAREN = "[karen] "
KAREN_INDENT = " " * len(KAREN)
FINDING_WIDTH = 160
THINKING = "thinking..."
DIM = "\x1b[2m"
RESET = "\x1b[0m"
# Control characters (Unicode category Cc), lone surrogates, and the codes that
# change the direction of text. A no-break space or a joiner is part of the text.
UNSAFE = re.compile(
    r"[\x00-\x1f\x7f-\x9f\ud800-\udfff\u061c\u200e\u200f\u202a-\u202e\u2066-\u2069]"
)


def replace_unsafe(text: str, keep: str = "") -> str:
    """`text` with each unsafe character replaced, except those in `keep`."""
    return UNSAFE.sub(lambda m: m.group() if m.group() in keep else "\ufffd", text)


def one_line(text: str, width: int = 80) -> str:
    """The non-empty lines of `text` joined with " | ", cut to `width`.

    A control character, such as an escape code that would erase the line from the
    terminal, or a text direction code, is replaced; a tab becomes a space.
    """
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    joined = replace_unsafe(" | ".join(lines).replace("\t", " "))
    return joined[:width] + "..." if len(joined) > width else joined


def show_args(args: dict[str, Any]) -> str:
    return "  ".join(f"{name}={one_line(str(value))}" for name, value in args.items())


class Renderer:
    """Prints one turn: streamed text, tool steps, notices and token totals."""

    def __init__(self) -> None:
        self._streamed_this_reply = False
        self._step = 0
        self._input_tokens = 0
        self._output_tokens = 0
        self._usage_reported = False
        self._thinking_shown = False  # "thinking..." was printed for this reply
        self._thinking_line_open = False  # ... and nothing has followed it yet

    def reasoning(self, text: str) -> None:
        """Print "thinking..." when a reply's reasoning starts, dim in a terminal.

        The reasoning itself is not shown: it can run to dozens of lines.
        """
        if text and not self._thinking_shown:
            self._thinking_shown = self._thinking_line_open = True
            shown = f"{DIM}{THINKING}{RESET}" if sys.stdout.isatty() else THINKING
            print(shown, end="", flush=True)

    def token(self, text: str) -> None:
        if text:
            self._end_thinking()
            self._streamed_this_reply = True
            print(text, end="", flush=True)

    def _end_thinking(self) -> None:
        """Start a new line after "thinking...", so the reply does not follow it."""
        if self._thinking_line_open:
            self._thinking_line_open = False
            print()

    def model_done(self, message: AIMessage) -> None:
        """Finish a reply. A model that did not stream has its text printed here."""
        self._end_thinking()
        self._step += 1
        has_calls = bool(message.tool_calls or message.invalid_tool_calls)
        if not message.text.strip():
            if not has_calls:
                print("(no reply)")
        elif self._streamed_this_reply:
            print()
        else:
            print(message.text)
        self._streamed_this_reply = False
        self._thinking_shown = False
        if message.response_metadata.get("finish_reason") == "length":
            print("(reply cut off by the output limit)")
        for call in message.tool_calls:
            args = show_args(call["args"])
            print(f"[step {self._step}] {call['name']}  {args}".rstrip())
        for call in message.invalid_tool_calls:
            print(
                f"[step {self._step}] {call['name']}  (arguments were not valid JSON)"
            )
        self._count(message.usage_metadata)

    def routed(self, choice: Choice) -> None:
        """Name the mode the router chose, and count the tokens it used."""
        print(f"[mode] {choice.mode}")
        self._count(choice.usage)

    def _count(self, usage: UsageMetadata | None) -> None:
        if usage:
            self._usage_reported = True
            self._input_tokens += usage["input_tokens"]
            self._output_tokens += usage["output_tokens"]

    def tool_result(self, message: ToolMessage) -> None:
        prefix = "error: " if message.status == "error" else ""
        print(f"{STEP_INDENT}{prefix}{one_line(message.text)}")

    def turn_done(self, stopped_at_limit: bool) -> None:
        if stopped_at_limit:
            print("Stopped: step limit reached (raise it with --max-steps).")
        if self._usage_reported:
            print(f"tokens: {self._input_tokens:,} in / {self._output_tokens:,} out")


class TokenPrinter(BaseCallbackHandler):
    """Hands each token a streaming model produces to the renderer.

    With `show_reasoning`, the renderer is told when a model streams reasoning
    before its reply.
    """

    def __init__(self, renderer: Renderer, show_reasoning: bool = False) -> None:
        self._renderer = renderer
        self._show_reasoning = show_reasoning

    def on_llm_new_token(
        self,
        token: str | list[str | dict[str, Any]],
        *,
        chunk: GenerationChunk | ChatGenerationChunk | None = None,
        **kwargs: Any,
    ) -> None:
        if self._show_reasoning and isinstance(chunk, ChatGenerationChunk):
            kept = chunk.message.additional_kwargs
            self._renderer.reasoning(kept.get("reasoning_content", ""))
        # Content blocks can hold text too, but only plain string tokens are
        # printed live; model_done prints the text of a reply that streamed none.
        if isinstance(token, str):
            self._renderer.token(token)


class CodePrinter:
    """Prints what the code step does: each block, what it showed, the answer."""

    def started(self, language: str, code: str) -> None:
        count = len(code.splitlines())
        print(f"[run] {language}, {count} {'line' if count == 1 else 'lines'}")

    def refused(self, reason: str) -> None:
        print(f"[not run] {reason}")

    def searched(self, query: str) -> None:
        print(f"{RUN_INDENT}search: {one_line(query)}")

    def finished(self, result: CodeResult) -> None:
        parts = {
            "stdout": result.stdout,
            "stderr": result.stderr,
            "exception": last_line(result.exception or ""),
        }
        lines = [
            f"{RUN_INDENT}{name}: {one_line(text)}"
            for name, text in parts.items()
            if text.strip()
        ]
        print("\n".join(lines) or f"{RUN_INDENT}(no output)")

    def answered(self, text: str) -> None:
        """Print the answer in full. Code wrote it, so it is made safe like the rest.

        Line ends and tabs stay; a carriage return could overwrite the line.
        """
        print(replace_unsafe(text.replace("\r\n", "\n"), keep="\n\t"))


def last_line(text: str) -> str:
    """The last line of `text` with a letter or digit, so not a blank or a border.

    A traceback ends with its error; an exception group ends with a border.
    """
    lines = [line for line in text.splitlines() if any(c.isalnum() for c in line)]
    return lines[-1] if lines else ""


class KarenPrinter:
    """Prints how the check of the work goes, and every search she makes.

    It is her progress too, but shows only her searches. Everything she says comes
    from a model, so it is made safe and cut to one line.
    """

    def checking(self, changes: list[Change]) -> None:
        count = len(changes)
        print(f"{KAREN}checking {count} changed {'file' if count == 1 else 'files'}")

    def judged(self, inspection: Inspection) -> None:
        if inspection.not_copied.names:
            names = ", ".join(inspection.not_copied.names)
            if inspection.not_copied.more:
                names += f" and {inspection.not_copied.more} more"
            print(f"{KAREN}could not copy: {one_line(names, FINDING_WIDTH)}")
        if inspection.report is None:
            print(f"{KAREN}not checked: she gave no usable report")
        else:
            print_verdict(inspection.report)
        if inspection.input_tokens or inspection.output_tokens:
            print(
                f"karen tokens: {inspection.input_tokens:,} in "
                f"/ {inspection.output_tokens:,} out"
            )

    def sent_back(self) -> None:
        print(f"{KAREN}sent back for one more attempt")

    def not_checked(self, reason: str) -> None:
        print(f"{KAREN}not checked: {reason}")

    def searched(self, query: str) -> None:
        print(f"{KAREN}search: {one_line(query)}")

    def started(self, language: str, code: str) -> None:
        pass

    def refused(self, reason: str) -> None:
        pass

    def finished(self, result: CodeResult) -> None:
        pass

    def answered(self, text: str) -> None:
        pass


def print_verdict(report: Report) -> None:
    """The go or no, then each point that failed, then what nobody asked for."""
    failed = [item for item in report.items if not is_proven(item)]
    total = len(report.items)
    points = f"{total} {'point' if total == 1 else 'points'}"
    if not report.items:
        print(f"{KAREN}no: she listed no points")
    elif is_go(report):
        print(f"{KAREN}go: {total} of {points} proven")
    else:
        print(f"{KAREN}no: {len(failed)} of {points} failed")
    for item in failed:
        print(f"{KAREN_INDENT}{status_label(item)}: {finding_text(item)}")
    for text in report.unrequested:
        print(f"{KAREN_INDENT}unrequested: {one_line(text, FINDING_WIDTH)}")


def finding_text(item: Item) -> str:
    """What was required and what she found, on one line (blank evidence is left out)."""
    return one_line(f"{item.requirement}\n{item.evidence}", FINDING_WIDTH)
