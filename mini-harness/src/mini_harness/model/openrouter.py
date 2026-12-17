from collections.abc import Sequence

from langchain_core.language_models import LanguageModelInput
from langchain_core.messages import AIMessage
from langchain_core.runnables import Runnable
from langchain_core.tools import BaseTool
from langchain_openrouter import ChatOpenRouter


def openrouter_model(
    model_id: str, tools: Sequence[BaseTool] = (), stop: Sequence[str] = ()
) -> Runnable[LanguageModelInput, AIMessage]:
    """Reads OPENROUTER_API_KEY from the environment. Streams so tokens print live.

    With no tools, the request offers none; with no stop sequences, it has none.
    """
    model = ChatOpenRouter(model=model_id, streaming=True)
    bound = model.bind_tools(tools) if tools else model
    return bound.bind(stop=list(stop)) if stop else bound
