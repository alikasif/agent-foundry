from langchain_openrouter import ChatOpenRouter


def openrouter_model(model_id: str) -> ChatOpenRouter:
    """Reads OPENROUTER_API_KEY from the environment."""
    return ChatOpenRouter(model=model_id)
