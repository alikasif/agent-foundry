from dataclasses import dataclass
from typing import Literal

from langchain_core.messages import HumanMessage, SystemMessage, UsageMetadata

from mini_harness.agent.steps import Model, shorten

Mode = Literal["react", "codeact"]

ROUTER_PROMPT = """\
Choose how an agent should do the user's task. Reply with one word, tools or code.
tools: simple actions, such as reading or editing a file or running a command; \
looking things up on the web; conversation and questions.
code: work for a program, such as calculating, going through data or many files, \
or combining results.
The last question and answer, if any, are only there because the task may refer to them."""
CODE_WORD = "code"
EARLIER_LIMIT = 1_000  # characters of the last question, and of the last answer


@dataclass(frozen=True)
class Exchange:
    question: str
    answer: str


@dataclass(frozen=True)
class Choice:
    mode: Mode
    usage: UsageMetadata | None = None  # tokens the routing call used, if it was made


def choose_mode(model: Model, question: str, last: Exchange | None) -> Choice:
    """Ask the model which loop should do the task. Errors from the model pass on.

    `last` is shown because the task may refer to it, such as "do the same again".
    """
    reply = model.invoke(
        [SystemMessage(ROUTER_PROMPT), HumanMessage(task_text(question, last))]
    )
    mode: Mode = "codeact" if reply.text.strip().lower() == CODE_WORD else "react"
    return Choice(mode, reply.usage_metadata)


def task_text(question: str, last: Exchange | None) -> str:
    task = f"Task: {question}"
    if last is None:
        return task
    return (
        f"Last question: {shorten(last.question, EARLIER_LIMIT)}\n"
        f"Last answer: {shorten(last.answer, EARLIER_LIMIT)}\n"
        f"\n{task}"
    )
