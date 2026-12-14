import pytest
from langchain_core.runnables import RunnableBinding
from langchain_core.tools import tool

from mini_harness.model.openrouter import openrouter_model


@tool
def echo(text: str) -> str:
    """Return the text."""
    return text


@tool
def shout(text: str) -> str:
    """Return the text in capitals."""
    return text.upper()


def test_the_model_is_offered_the_tools(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "dummy-key")

    model = openrouter_model("some/model", [echo, shout])

    assert isinstance(model, RunnableBinding)
    offered = [spec["function"]["name"] for spec in model.kwargs["tools"]]
    assert offered == ["echo", "shout"]
