from typing import Literal, Protocol

from langchain_core.messages import AIMessage, HumanMessage
from langgraph.graph import MessagesState

from mini_harness.agent.steps import RESULT_LIMIT, Save, StateUpdate, cut, unfinished
from mini_harness.agent.text import clean_text
from mini_harness.codeact.blocks import (
    EMPTY_REPLY,
    NOT_MARKED,
    Block,
    find_blocks,
    is_empty,
    unmarked_ending,
)
from mini_harness.codeact.observation import is_observation, observation
from mini_harness.codeact.search import BlockSearch
from mini_harness.sandbox.base import CodeResult, CodeSession
from mini_harness.tools.web_search.tool import SearchClient

NO_ANSWER = "(FINAL was called with no answer)"


def never_saved(text: str) -> str:
    """The save for a fixed note, which is far too short to be saved."""
    raise AssertionError(f"a fixed note was long enough to be saved: {text!r}")


# What the model is shown when a reply ended with a block that was not marked run,
# and when a reply was empty.
NOT_MARKED_NOTE = observation([CodeResult("", "", NOT_MARKED, None)], never_saved)
EMPTY_NOTE = observation([CodeResult("", "", EMPTY_REPLY, None)], never_saved)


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
    save: Save,
    max_steps: int,
) -> StateUpdate:
    """Run the blocks in the last reply in order, and show the model the results.

    A block that calls FINAL ends the step: the later blocks are skipped, and the
    answer follows the results, so that two replies never follow each other.
    """
    reply = state["messages"][-1]
    assert isinstance(reply, AIMessage)  # after_model only routes here after a reply
    if reason := unfinished(reply):
        progress.refused(reason)
        return {"messages": [observation([CodeResult("", "", reason, None)], save)]}
    results: list[CodeResult] = []
    for block in blocks_to_run(state, max_steps):
        results.append(run_block(block, session, client, progress))
        if results[-1].final is not None:
            answer = clean_text(answer_text(results[-1]))
            progress.answered(answer)
            observed = observation(results, save)
            return {"messages": [observed, AIMessage(cut(answer, RESULT_LIMIT, save))]}
    return {"messages": [observation(results, save)]}


def blocks_to_run(state: MessagesState, max_steps: int) -> list[Block]:
    """The blocks of the last reply that the code step handles.

    A reply with none of its own may still be refused, so the model is told.
    """
    reply = state["messages"][-1]
    assert isinstance(reply, AIMessage)
    if blocks := find_blocks(reply.text):
        return blocks
    refusal = refused_reply(state, max_steps)
    return [refusal] if refusal else []


def refused_reply(state: MessagesState, max_steps: int) -> Block | None:
    """A refused block for a reply with no block of its own, or None.

    Two kinds of reply are refused: an empty one, and one that ends with an
    unmarked block just after code was run (otherwise the block is an example).
    Never straight after a note, so the two cannot trigger each other, and never
    when no step is left to try again: then the reply is the answer.
    """
    *earlier, reply = state["messages"]
    assert isinstance(reply, AIMessage)
    if out_of_steps(state, max_steps):
        return None
    after_result = is_observation(earlier[-1])
    if after_result and earlier[-1].text in (EMPTY_NOTE.text, NOT_MARKED_NOTE.text):
        return None
    if is_empty(reply.text):
        # An empty reply that was cut off is not refused: the turn ends.
        return None if unfinished(reply) else Block("", "", problem=EMPTY_REPLY)
    return unmarked_ending(reply.text) if after_result else None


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
        return stdout.rstrip("\n") if stdout.strip() else NO_ANSWER
    if not stdout.strip():
        return final
    return stdout + ("" if stdout.endswith("\n") else "\n") + final


def after_model(state: MessagesState, max_steps: int) -> Literal["code", "__end__"]:
    """Go to the code step if the reply has blocks for it, otherwise end the turn."""
    reply = state["messages"][-1]
    if isinstance(reply, AIMessage) and blocks_to_run(state, max_steps):
        return "code"
    return "__end__"


def after_code(state: MessagesState, max_steps: int) -> Literal["model", "__end__"]:
    """Go back to the model, unless there is an answer or all the steps are used."""
    if isinstance(state["messages"][-1], AIMessage):
        return "__end__"  # a block called FINAL
    return "__end__" if out_of_steps(state, max_steps) else "model"


def out_of_steps(state: MessagesState, max_steps: int) -> bool:
    """Whether the replies since the last message the user typed use all the steps.

    Observations are user messages too, so they are skipped.
    """
    steps = 0
    for message in reversed(state["messages"]):
        if isinstance(message, HumanMessage) and not is_observation(message):
            break
        if isinstance(message, AIMessage):
            steps += 1
    return steps >= max_steps
