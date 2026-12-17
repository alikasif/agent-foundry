from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, ToolMessage
from langchain_core.runnables import RunnableConfig

from mini_harness.router.conversation import Conversation
from mini_harness.terminal.render import Renderer, TokenPrinter

EXIT_WORD = "exit"


def run_turn(conversation: Conversation, text: str) -> None:
    """Send one user message to the loop chosen for it and print the reply as it
    streams in.

    The mode is named when the router chose it. A model that reasons first is shown
    as `thinking...` in codeact mode.
    """
    renderer = Renderer()
    choice = conversation.pick(text)
    if conversation.routes:
        renderer.routed(choice)
    config: RunnableConfig = {
        **conversation.config,
        "callbacks": [TokenPrinter(renderer, show_reasoning=choice.mode == "codeact")],
    }
    # Not stream_mode "messages": it runs the model on a worker thread, and
    # Ctrl+C then waits for the whole reply. Tokens come from the callback.
    last_message: BaseMessage | None = None
    for chunk in conversation.agents[choice.mode].stream(
        {"messages": [HumanMessage(text)]},
        config,
        stream_mode="updates",
        version="v2",
    ):
        if chunk["type"] != "updates":
            continue
        for node, update in chunk["data"].items():
            for message in update["messages"]:
                last_message = message
                # A FINAL answer is an AIMessage from the "code" node. The code
                # printer has already shown it.
                if isinstance(message, AIMessage) and node == "model":
                    renderer.model_done(message)
                elif isinstance(message, ToolMessage):
                    renderer.tool_result(message)
    conversation.finish(choice.mode, text)
    # A loop ends on the model's answer, unless the step limit cut it short.
    renderer.turn_done(stopped_at_limit=not isinstance(last_message, AIMessage))


def chat(conversation: Conversation) -> None:
    """Read messages until the user types "exit" or input ends."""
    while True:
        try:
            text = input("> ").strip()
        except EOFError:
            return
        if text == EXIT_WORD:
            return
        if text:
            run_turn(conversation, text)
