from collections.abc import Sequence

from langchain_core.messages import BaseMessage, HumanMessage

from mini_harness.agent.steps import shorten
from mini_harness.agent.text import clean_text
from mini_harness.sandbox.base import CodeResult

# Observations are user messages, as most providers have no other role for them.
# The tag lets the step counter tell them from what the user typed.
TAG = "observation"
# Every result starts with this tag. A model that writes it itself is inventing a
# result, so the model is told to stop at it, and find_blocks ignores what follows.
EXECUTION_OPEN = "<execution>"
STOP_SEQUENCE = "\n" + EXECUTION_OPEN
PART_LIMIT = 4_000  # characters of each of stdout, stderr and exception


def observation(results: Sequence[CodeResult]) -> HumanMessage:
    """One message that shows the model what each block did."""
    text = "\n".join(show(result) for result in results)
    return HumanMessage(clean_text(text), additional_kwargs={TAG: True})


def is_observation(message: BaseMessage) -> bool:
    """Whether this message was built by `observation`, not typed by the user."""
    return bool(message.additional_kwargs.get(TAG))


def show(result: CodeResult) -> str:
    """One result as the model sees it: its three parts, each in its own tag."""
    stdout, stderr, exception = (
        shorten(part, PART_LIMIT)
        for part in (result.stdout, result.stderr, result.exception or "")
    )
    return (
        f"{EXECUTION_OPEN}\n"
        f"<stdout>{stdout}</stdout>\n"
        f"<stderr>{stderr}</stderr>\n"
        f"<exception>{exception}</exception>\n"
        "</execution>"
    )
