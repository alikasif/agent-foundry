from typing import Literal

from langchain_core.messages import AIMessage, HumanMessage
from langgraph.graph import MessagesState

from mini_harness.agent.steps import StateUpdate, unfinished
from mini_harness.codeact.blocks import Block, find_blocks
from mini_harness.codeact.observation import is_observation, observation
from mini_harness.sandbox.base import CodeResult, CodeSession


def code_step(state: MessagesState, session: CodeSession) -> StateUpdate:
    """Run the blocks in the last reply, in order, and show the model the results."""
    reply = state["messages"][-1]
    assert isinstance(reply, AIMessage)  # after_model only routes here after a reply
    if reason := unfinished(reply):
        return {"messages": [observation([CodeResult("", "", reason)])]}
    results = [run_block(block, session) for block in find_blocks(reply.text)]
    return {"messages": [observation(results)]}


def run_block(block: Block, session: CodeSession) -> CodeResult:
    """Run one block. A block with a problem is not run; the problem is the result."""
    if block.problem:
        return CodeResult("", "", block.problem)
    return session.run(block.language, block.code)


def after_model(state: MessagesState) -> Literal["code", "__end__"]:
    """Run code if the reply has any blocks marked run, otherwise end the turn."""
    reply = state["messages"][-1]
    if isinstance(reply, AIMessage) and find_blocks(reply.text):
        return "code"
    return "__end__"


def after_code(state: MessagesState, max_steps: int) -> Literal["model", "__end__"]:
    """Go back to the model, unless this question has already used all its steps."""
    steps = 0
    for message in reversed(state["messages"]):
        if isinstance(message, HumanMessage) and not is_observation(message):
            break
        if isinstance(message, AIMessage):
            steps += 1
    return "__end__" if steps >= max_steps else "model"
