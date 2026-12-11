"""How a turn is shown, in the chat and in a goal."""

from collections.abc import AsyncGenerator
from contextlib import aclosing

from harness.agent.session import Step
from harness.chat.commands.registry import ChatContext
from harness.chat.memory_lines import MemoryLines
from harness.chat.render import render_step
from harness.workspace.changes import Change


async def show_steps(context: ChatContext, steps: AsyncGenerator[Step]) -> str | None:
    """Trace, count and print the steps of one turn. Returns its last error."""
    memory_lines = MemoryLines(context.console)
    error = None
    async with aclosing(steps):  # closing it is what ends the turn
        async for step in steps:
            context.trace.write(step.kind, step.name, step.data)
            context.meter.note(step)
            if not memory_lines.show(step):
                render_step(context.console, step)
            context.meter.estimate(step)
            if step.kind == "error":
                error = step.data["message"]
    return error


def say_changed(context: ChatContext, changes: list[Change]) -> None:
    context.say(f"{len(changes)} files changed - /diff, /apply")
