from typing import Protocol

from langchain_core.messages import AIMessage, BaseMessage, SystemMessage
from langgraph.graph import MessagesState

StateUpdate = dict[str, list[BaseMessage]]


class Model(Protocol):
    def invoke(self, messages: list[BaseMessage], /) -> AIMessage: ...


def model_step(state: MessagesState, model: Model, prompt: str) -> StateUpdate:
    """Ask the model for the next reply. The prompt is sent first but never stored."""
    reply = model.invoke([SystemMessage(prompt), *state["messages"]])
    return {"messages": [reply]}
