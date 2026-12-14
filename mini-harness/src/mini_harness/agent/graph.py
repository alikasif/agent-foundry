from functools import partial

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.graph.state import CompiledStateGraph

from mini_harness.agent.steps import Model, model_step


def build_agent(model: Model, prompt: str) -> CompiledStateGraph:
    graph = StateGraph(MessagesState)
    graph.add_node("model", partial(model_step, model=model, prompt=prompt))
    graph.add_edge(START, "model")
    graph.add_edge("model", END)
    return graph.compile(checkpointer=InMemorySaver())
