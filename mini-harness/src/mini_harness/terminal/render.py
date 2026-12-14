from typing import Any

from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.messages import AIMessage, ToolMessage

STEP_INDENT = " " * len("[step 1] ")


def one_line(text: str, width: int = 80) -> str:
    """The first line of `text`, cut to `width`, with a count of the lines left out."""
    first, *rest = text.strip().splitlines() or [""]
    if len(first) > width:
        first = first[:width] + "..."
    if rest:
        first += f" ... ({len(rest)} more {'line' if len(rest) == 1 else 'lines'})"
    return first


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

    def token(self, text: str) -> None:
        if text:
            self._streamed_this_reply = True
            print(text, end="", flush=True)

    def model_done(self, message: AIMessage) -> None:
        """Finish a reply. A model that did not stream has its text printed here."""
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
        for call in message.tool_calls:
            args = show_args(call["args"])
            print(f"[step {self._step}] {call['name']}  {args}".rstrip())
        for call in message.invalid_tool_calls:
            name = call["name"] or "(no name)"
            print(f"[step {self._step}] {name}  (arguments were not valid JSON)")
        if message.usage_metadata:
            self._usage_reported = True
            self._input_tokens += message.usage_metadata["input_tokens"]
            self._output_tokens += message.usage_metadata["output_tokens"]

    def tool_result(self, message: ToolMessage) -> None:
        prefix = "error: " if message.status == "error" else ""
        print(f"{STEP_INDENT}{prefix}{one_line(message.text)}")

    def turn_done(self, stopped_at_limit: bool) -> None:
        if stopped_at_limit:
            print("Stopped: step limit reached (raise it with --max-steps).")
        if self._usage_reported:
            print(f"tokens: {self._input_tokens:,} in / {self._output_tokens:,} out")


class TokenPrinter(BaseCallbackHandler):
    """Hands each token a streaming model produces to the renderer."""

    def __init__(self, renderer: Renderer) -> None:
        self._renderer = renderer

    def on_llm_new_token(
        self, token: str | list[str | dict[str, Any]], **kwargs: Any
    ) -> None:
        # Content blocks can hold text too, but only plain string tokens are
        # printed live; model_done prints the text of a reply that streamed none.
        if isinstance(token, str):
            self._renderer.token(token)
