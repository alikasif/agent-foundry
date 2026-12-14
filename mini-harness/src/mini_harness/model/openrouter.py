from langchain_openrouter import ChatOpenRouter


def openrouter_model(model_id: str) -> ChatOpenRouter:
    """Reads OPENROUTER_API_KEY from the environment. Streams so tokens print live."""
    return ChatOpenRouter(model=model_id, streaming=True)
