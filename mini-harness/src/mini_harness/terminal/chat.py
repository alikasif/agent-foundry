from dataclasses import dataclass
from pathlib import Path

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, ToolMessage
from langchain_core.runnables import RunnableConfig

from mini_harness.karen.changes import take_snapshot
from mini_harness.karen.check import Verdicts, check_work
from mini_harness.karen.inspect import Inspector
from mini_harness.router.choose import Mode
from mini_harness.router.conversation import Conversation
from mini_harness.terminal.render import Renderer, TokenPrinter

EXIT_WORD = "exit"


@dataclass(frozen=True)
class Workbench:
    """What checks the work after a turn: the folder, who inspects it, who shows it."""

    root: Path
    inspector: Inspector
    verdicts: Verdicts


def run_turn(conversation: Conversation, text: str, work: Workbench) -> None:
    """Send one user message to the loop chosen for it and print the reply as it
    streams in. If the turn changed files, she then inspects the work.

    The mode is named when the router chose it. A model that reasons first is shown
    as `thinking...` in codeact mode.
    """
    renderer = Renderer()
    choice = conversation.pick(text)
    if conversation.routes:
        renderer.routed(choice)
    before = take_snapshot(work.root)
    earlier = conversation.last
    show_turn(conversation, choice.mode, text, renderer)
    check_work(
        work.root,
        before,
        text,
        earlier,
        lambda: conversation.answer(choice.mode),
        lambda message: show_turn(conversation, choice.mode, message, Renderer()),
        work.inspector,
        work.verdicts,
    )
    conversation.finish(choice.mode, text)


def show_turn(
    conversation: Conversation, mode: Mode, text: str, renderer: Renderer
) -> None:
    """Give a message to the loop `mode`, print its steps, then the turn's totals."""
    last_message = send(conversation, mode, text, renderer)
    # A loop ends on the model's answer, unless the step limit cut it short.
    renderer.turn_done(stopped_at_limit=not isinstance(last_message, AIMessage))


def send(
    conversation: Conversation, mode: Mode, text: str, renderer: Renderer
) -> BaseMessage | None:
    """Give a message to the loop `mode`, and print its steps as they happen.

    Returns the last message the loop produced.
    """
    config: RunnableConfig = {
        **conversation.config,
        "callbacks": [TokenPrinter(renderer, show_reasoning=mode == "codeact")],
    }
    # Not stream_mode "messages": it runs the model on a worker thread, and
    # Ctrl+C then waits for the whole reply. Tokens come from the callback.
    last_message: BaseMessage | None = None
    for chunk in conversation.agents[mode].stream(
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
    return last_message


def chat(conversation: Conversation, work: Workbench) -> None:
    """Read messages until the user types "exit" or input ends."""
    while True:
        try:
            text = input("> ").strip()
        except EOFError:
            return
        if text == EXIT_WORD:
            return
        if text:
            run_turn(conversation, text, work)
