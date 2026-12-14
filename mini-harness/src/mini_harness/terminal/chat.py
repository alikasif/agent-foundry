from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.runnables import RunnableConfig
from langgraph.graph.state import CompiledStateGraph

from mini_harness.terminal.render import Renderer

THREAD: RunnableConfig = {"configurable": {"thread_id": "chat"}}
EXIT_WORD = "exit"


def run_turn(agent: CompiledStateGraph, text: str) -> None:
    """Send one user message and print the reply as it streams in."""
    renderer = Renderer()
    chunks = agent.stream(
        {"messages": [HumanMessage(text)]},
        THREAD,
        stream_mode=["messages", "updates"],
        version="v2",
    )
    for chunk in chunks:
        if chunk["type"] == "messages":
            message, _metadata = chunk["data"]
            renderer.token(message.text)
        elif chunk["type"] == "updates":
            for update in chunk["data"].values():
                for message in update["messages"]:
                    if isinstance(message, AIMessage):
                        renderer.model_done(message)
    renderer.turn_done()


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
