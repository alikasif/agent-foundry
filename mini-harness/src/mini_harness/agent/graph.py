from collections.abc import Sequence
from functools import partial

from langchain_core.tools import BaseTool
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import START, MessagesState, StateGraph
from langgraph.graph.state import CompiledStateGraph

from mini_harness.agent.steps import (
    Model,
    Save,
    after_model,
    after_tools,
    model_step,
    tool_step,
)


def build_agent(
    model: Model,
    tools: Sequence[BaseTool],
    prompt: str,
    save: Save,
    max_steps: int = 30,
) -> CompiledStateGraph:
    """The ReAct loop: model, then tools if it asked for any, then model again."""
    # MessagesState is a TypedDict, which StateGraph accepts, but pyrefly does not
    # match it to LangGraph's TypedDict protocols.
    graph = StateGraph(MessagesState)  # pyrefly: ignore[bad-specialization]
    graph.add_node("model", partial(model_step, model=model, prompt=prompt))
    graph.add_node(
        "tools", partial(tool_step, tools={t.name: t for t in tools}, save=save)
    )
    graph.add_edge(START, "model")
    graph.add_conditional_edges("model", after_model)
    graph.add_conditional_edges("tools", partial(after_tools, max_steps=max_steps))
    agent = graph.compile(checkpointer=InMemorySaver())
    # Each step is two graph supersteps; the extra 5 is slack, as the step limit,
    # not this one, should end a turn.
    return agent.with_config(recursion_limit=2 * max_steps + 5)
