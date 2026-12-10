"""``/diff``, ``/apply`` and ``/reset``: the copy and your folder."""

import signal
from dataclasses import asdict

from harness.chat.commands.registry import ChatContext, Command, _on_sigint
from harness.chat.render import render_applied, render_changes, render_diff
from harness.workspace.apply import apply_changes
from harness.workspace.changes import diff_text
from harness.workspace.source import WorkspaceError


def _diff(context: ChatContext, _: str) -> None:
    changes = context.changes()
    if changes:
        render_diff(context.console, diff_text(context.session.copy, changes))
    elif changes is not None:
        context.say("no changes")


def _apply(context: ChatContext, _: str) -> None:
    if context.session.pause_failed:
        context.say(
            "cannot apply: the sandbox could not be paused, so code still running"
            " there could change a file after you saw it - /reset starts a clean one"
        )
        return
    # Found once: what is listed here is exactly what is applied.
    changes = context.changes()
    if not changes:
        if changes is not None:
            context.say("no changes")
        return
    copy = context.session.copy
    context.say(f"changes for {copy.source}:")
    render_changes(context.console, changes)
    # A diff that shows the content starts with its "---" line.
    unshown = [
        change.path
        for change in changes
        if not diff_text(copy, [change]).startswith("--- ")
    ]
    if unshown:
        names = ", ".join(unshown)
        context.say(f"would be applied without having been shown: {names}")
    if not context.ask(f"apply these {len(changes)} changes?"):
        context.say("not applied")
        return
    try:
        with _on_sigint(signal.SIG_IGN):  # not to be stopped halfway
            result = apply_changes(copy, changes)
    except (WorkspaceError, OSError) as error:
        context.say(f"could not apply: {' '.join(str(error).split())}")
        return
    render_applied(context.console, result)
    context.trace.write("apply", data=asdict(result))


def _reset(context: ChatContext, _: str) -> None:
    changes = context.changes()
    if changes is None or changes:
        count = "some" if changes is None else str(len(changes))
        context.say(f"{count} files are not applied; a new session will not have them")
        if not context.ask("reset anyway?"):
            context.say("not reset")
            return
    context.restart()


DIFF = Command("/diff", "/diff   show what changed in the copy", _diff)
APPLY = Command("/apply", "/apply  write the changes into your folder", _apply)
RESET = Command("/reset", "/reset  start over with a new copy of your folder", _reset)
