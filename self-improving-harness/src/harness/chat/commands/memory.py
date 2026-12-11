"""``/memory`` and ``/forget N``."""

from harness.chat.commands.registry import ChatContext, Command


def _memory(context: ChatContext, words: str) -> None:
    context.notes.memory(words)


def _forget(context: ChatContext, number: str) -> None:
    context.notes.forget(number)


MEMORY = Command(
    "/memory",
    "/memory the notes kept across chats; /memory <words> searches them",
    _memory,
    takes_argument=True,
)
FORGET = Command(
    "/forget",
    "/forget N  delete note N, as /memory shows it",
    _forget,
    takes_argument=True,
)
