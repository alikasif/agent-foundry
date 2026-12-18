from functools import partial

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import START, MessagesState, StateGraph
from langgraph.graph.state import CompiledStateGraph

from mini_harness.agent.steps import Model, Save, model_step
from mini_harness.codeact.steps import Progress, after_code, after_model, code_step
from mini_harness.sandbox.base import CodeSession
from mini_harness.tools.web_search.tool import SearchClient


def build_code_agent(
    model: Model,
    session: CodeSession,
    client: SearchClient,
    progress: Progress,
    prompt: str,
    save: Save,
    max_steps: int = 30,
) -> CompiledStateGraph:
    """The CodeAct loop: model, then its code blocks if it wrote any, then model."""
    # MessagesState is a TypedDict, which StateGraph accepts, but pyrefly does not
    # match it to LangGraph's TypedDict protocols.
    graph = StateGraph(MessagesState)  # pyrefly: ignore[bad-specialization]
    graph.add_node("model", partial(model_step, model=model, prompt=prompt))
    graph.add_node(
        "code",
        partial(
            code_step,
            session=session,
            client=client,
            progress=progress,
            save=save,
            max_steps=max_steps,
        ),
    )
    graph.add_edge(START, "model")
    graph.add_conditional_edges("model", partial(after_model, max_steps=max_steps))
    graph.add_conditional_edges("code", partial(after_code, max_steps=max_steps))
    agent = graph.compile(checkpointer=InMemorySaver())
    # Each step is two graph supersteps; the extra 5 is slack, as the step limit,
    # not this one, should end a turn.
    return agent.with_config(recursion_limit=2 * max_steps + 5)
