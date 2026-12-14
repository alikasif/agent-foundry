import time
from collections.abc import Iterator
from typing import Any

from langchain_core.callbacks import CallbackManagerForLLMRun
from langchain_core.language_models import GenericFakeChatModel
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatGenerationChunk


class ScriptedModel:
    """A model that returns the given replies in order and records what it was sent."""

    def __init__(self, replies: list[str]) -> None:
        self._replies = list(replies)
        self.received: list[list[BaseMessage]] = []

    def invoke(self, messages: list[BaseMessage], /) -> AIMessage:
        self.received.append(list(messages))
        return AIMessage(content=self._replies.pop(0))


class StreamingModel(GenericFakeChatModel):
    """A chat model that streams its reply word by word, pausing before each word.

    Build it with `streaming=True`: the model only streams inside `invoke` when
    that is passed explicitly, as it is for the real OpenRouter model.
    """

    streaming: bool = True
    delay_seconds: float = 0.0

    def _stream(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: CallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> Iterator[ChatGenerationChunk]:
        for chunk in super()._stream(messages, stop, run_manager, **kwargs):
            time.sleep(self.delay_seconds)
            yield chunk
