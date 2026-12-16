from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, ToolMessage
from langchain_core.runnables import RunnableConfig
from langgraph.graph.state import CompiledStateGraph

from mini_harness.terminal.render import Renderer, TokenPrinter

THREAD_ID = "chat"
EXIT_WORD = "exit"


def run_turn(agent: CompiledStateGraph, text: str) -> None:
    """Send one user message and print the reply as it streams in."""
    renderer = Renderer()
    config: RunnableConfig = {
        "configurable": {"thread_id": THREAD_ID},
        "callbacks": [TokenPrinter(renderer)],
    }
    # Not stream_mode "messages": it runs the model on a worker thread, and
    # Ctrl+C then waits for the whole reply. Tokens come from the callback.
    last_message: BaseMessage | None = None
    for chunk in agent.stream(
        {"messages": [HumanMessage(text)]},
        config,
        stream_mode="updates",
        version="v2",
    ):
        if chunk["type"] != "updates":
            continue
        for update in chunk["data"].values():
            for message in update["messages"]:
                last_message = message
                if isinstance(message, AIMessage):
                    renderer.model_done(message)
                elif isinstance(message, ToolMessage):
                    renderer.tool_result(message)
    # A loop ends on the model's answer, unless the step limit cut it short.
    renderer.turn_done(stopped_at_limit=not isinstance(last_message, AIMessage))


def chat(agent: CompiledStateGraph) -> None:
    """Read messages until the user types "exit" or input ends."""
    while True:
        try:
            text = input("> ").strip()
        except EOFError:
            return
        if text == EXIT_WORD:
            return
        if text:
            run_turn(agent, text)
