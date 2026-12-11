"""``/help``, ``/usage`` and ``/plan``."""

from harness.chat.commands.registry import ChatContext, Command
from harness.chat.render import render_current_plan


def _help(context: ChatContext, _: str) -> None:
    for line in context.help_lines():
        context.say(line)


def _usage(context: ChatContext, _: str) -> None:
    context.meter.show_totals()


def _plan(context: ChatContext, _: str) -> None:
    render_current_plan(context.console, context.session.plan_text)


HELP = Command("/help", "/help   this list", _help)
USAGE = Command("/usage", "/usage  what this chat has used so far", _usage)
PLAN = Command("/plan", "/plan   the plan the agent keeps across messages", _plan)
