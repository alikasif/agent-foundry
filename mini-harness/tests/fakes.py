from langchain_core.messages import AIMessage, BaseMessage


class ScriptedModel:
    """A model that returns the given replies in order and records what it was sent."""

    def __init__(self, replies: list[str]) -> None:
        self._replies = list(replies)
        self.received: list[list[BaseMessage]] = []

    def invoke(self, messages: list[BaseMessage], /) -> AIMessage:
        self.received.append(list(messages))
        return AIMessage(content=self._replies.pop(0))
