from collections.abc import Sequence

from langchain_core.messages import BaseMessage, HumanMessage

from mini_harness.agent.text import clean_text
from mini_harness.sandbox.base import CodeResult

# Observations are user messages, as most providers have no other role for them.
# The tag lets the step counter tell them from what the user typed.
TAG = "observation"


def observation(results: Sequence[CodeResult]) -> HumanMessage:
    """One message that shows the model what each block did."""
    text = "\n".join(show(result) for result in results)
    return HumanMessage(clean_text(text), additional_kwargs={TAG: True})


def is_observation(message: BaseMessage) -> bool:
    """Whether this message was built by `observation`, not typed by the user."""
    return bool(message.additional_kwargs.get(TAG))


def show(result: CodeResult) -> str:
    """One result as the model sees it: its three parts, each in its own tag."""
    return (
        "<execution>\n"
        f"<stdout>{result.stdout}</stdout>\n"
        f"<stderr>{result.stderr}</stderr>\n"
        f"<exception>{result.exception or ''}</exception>\n"
        "</execution>"
    )
