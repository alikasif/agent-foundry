from typing import Any

from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.messages import AIMessage


class Renderer:
    """Prints one turn: streamed text, notices and token totals."""

    def __init__(self) -> None:
        self._streamed_this_reply = False
        self._input_tokens = 0
        self._output_tokens = 0
        self._usage_reported = False

    def token(self, text: str) -> None:
        self._streamed_this_reply = True
        print(text, end="", flush=True)

    def model_done(self, message: AIMessage) -> None:
        """Finish a reply. A model that did not stream has its text printed here."""
        if not message.text.strip():
            print("(no reply)")
        elif self._streamed_this_reply:
            print()
        else:
            print(message.text)
        self._streamed_this_reply = False
        if message.usage_metadata:
            self._usage_reported = True
            self._input_tokens += message.usage_metadata["input_tokens"]
            self._output_tokens += message.usage_metadata["output_tokens"]

    def turn_done(self) -> None:
        if self._usage_reported:
            print(f"tokens: {self._input_tokens:,} in / {self._output_tokens:,} out")


class TokenPrinter(BaseCallbackHandler):
    """Hands each token a streaming model produces to the renderer."""

    def __init__(self, renderer: Renderer) -> None:
        self._renderer = renderer

    def on_llm_new_token(
        self, token: str | list[str | dict[str, Any]], **kwargs: Any
    ) -> None:
        if isinstance(token, str):  # content blocks (images etc.) are not text
            self._renderer.token(token)
