from typing import Literal, Protocol

from langchain_core.messages import AIMessage, HumanMessage
from langgraph.graph import MessagesState

from mini_harness.agent.steps import StateUpdate, shorten, unfinished
from mini_harness.agent.text import clean_text
from mini_harness.codeact.blocks import Block, find_blocks
from mini_harness.codeact.observation import is_observation, observation
from mini_harness.codeact.search import BlockSearch
from mini_harness.sandbox.base import CodeResult, CodeSession
from mini_harness.tools.web_search.tool import SearchClient

NO_ANSWER = "(FINAL was called with no answer)"


class Progress(Protocol):
    """Told what the code step is doing, as it happens."""

    def started(self, language: str, code: str) -> None: ...

    def refused(self, reason: str) -> None: ...

    def searched(self, query: str) -> None: ...

    def finished(self, result: CodeResult) -> None: ...

    def answered(self, text: str) -> None: ...


def code_step(
    state: MessagesState,
    session: CodeSession,
    client: SearchClient,
    progress: Progress,
) -> StateUpdate:
    """Run the blocks in the last reply in order, and show the model the results.

    A block that calls FINAL ends the step: the later blocks are skipped, and the
    answer follows the results, so that two replies never follow each other.
    """
    reply = state["messages"][-1]
    assert isinstance(reply, AIMessage)  # after_model only routes here after a reply
    if reason := unfinished(reply):
        progress.refused(reason)
        return {"messages": [observation([CodeResult("", "", reason, None)])]}
    results: list[CodeResult] = []
    for block in find_blocks(reply.text):
        results.append(run_block(block, session, client, progress))
        if results[-1].final is not None:
            answer = clean_text(answer_text(results[-1]))
            progress.answered(answer)
            return {"messages": [observation(results), AIMessage(shorten(answer))]}
    return {"messages": [observation(results)]}


def run_block(
    block: Block, session: CodeSession, client: SearchClient, progress: Progress
) -> CodeResult:
    """Run one block. A block with a problem is not run; the problem is the result."""
    if block.problem:
        progress.refused(block.problem)
        return CodeResult("", "", block.problem, None)
    progress.started(block.language, block.code)
    search = BlockSearch(client, progress.searched)
    result = session.run(block.language, block.code, block.timeout, search)
    if result.final is None:
        progress.finished(result)
    return result


def answer_text(result: CodeResult) -> str:
    """What the user is shown: what the block printed, then what FINAL was given."""
    stdout, final = result.stdout, result.final or ""
    if not final.strip():
        return stdout if stdout.strip() else NO_ANSWER
    if not stdout.strip():
        return final
    return stdout + ("" if stdout.endswith("\n") else "\n") + final


def after_model(state: MessagesState) -> Literal["code", "__end__"]:
    """Run code if the reply has any blocks marked run, otherwise end the turn."""
    reply = state["messages"][-1]
    if isinstance(reply, AIMessage) and find_blocks(reply.text):
        return "code"
    return "__end__"


def after_code(state: MessagesState, max_steps: int) -> Literal["model", "__end__"]:
    """Go back to the model, unless there is an answer or all the steps are used."""
    if isinstance(state["messages"][-1], AIMessage):
        return "__end__"  # a block called FINAL
    steps = 0
    for message in reversed(state["messages"]):
        if isinstance(message, HumanMessage) and not is_observation(message):
            break
        if isinstance(message, AIMessage):
            steps += 1
    return "__end__" if steps >= max_steps else "model"
