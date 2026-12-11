"""Everything the chat prints.

Text from the agent or the folder is escaped with ``visible`` and handed to rich
as ``Text`` or code, never as ``str``: rich would read that as markup.

Only the harness's own lines start with ``MARK``. Whatever the agent wrote is
printed inside a box, so that every line of it, wrapped ones too, starts with the
box's side, with or without colour.
"""

from rich.console import Console
from rich.panel import Panel
from rich.syntax import Syntax
from rich.text import Text

from harness.agent.session import Step
from harness.metering.estimate import ROUGH_BELOW, Estimate
from harness.metering.usage import (
    Usage,
    format_cost,
    format_duration,
    format_tokens,
)
from harness.workspace.apply import ApplyResult
from harness.workspace.changes import Change, visible

_LANGUAGES = {"bash": ("command", "bash"), "python": ("code", "python")}
_RESULT_KEYS = {"output", "error", "exit_code", "timed_out", "restarted"}
_THEME = "monokai"
_QUERY_CHARS = 60  # of each query on screen
_LINE_CHARS = 200  # of the whole search line
_NOTE_CHARS = 160
MARK = "sih: "  # starts every line the harness says
_SAID = "bold magenta"


def _literal(text: object) -> Text:
    """Text of several lines, safe to print."""
    return Text(visible(str(text).replace("\r\n", "\n"), keep="\n\t"))


def _panel(console: Console, body: object, title: str, style: str = "none") -> None:
    shown = body if isinstance(body, Syntax) else _literal(body)
    console.print(Panel(shown, title=Text(visible(title)), border_style=style))


def _code(code: object, language: str, *, numbered: bool = True) -> Syntax:
    shown = _literal(code).plain
    # word_wrap: without it the end of a long line is cut off, and never seen.
    return Syntax(shown, language, theme=_THEME, line_numbers=numbered, word_wrap=True)


def say(console: Console, message: str) -> None:
    """One line, whatever it holds."""
    console.print(Text(MARK + visible(message), style=_SAID), soft_wrap=True)


def render_box(console: Console, title: str, text: str) -> None:
    """Text the model wrote, outside a step."""
    _panel(console, text, title)


def render_proposal(console: Console, proposal: dict) -> None:
    """Everything the user is asked to approve."""
    lines = [_plan(proposal), "", f"check: {proposal['check']}"]
    if proposal["findings"]:
        lines += ["", "findings for the agent:", proposal["findings"]]
    _panel(console, "\n".join(lines), "proposal", "cyan")


def render_step(console: Console, step: Step) -> None:
    data = step.data
    if step.kind == "text":
        _panel(console, data.get("text", ""), "reply")
    elif step.kind == "usage":  # for the trace and the totals, not for the screen
        return
    elif step.kind == "error":
        _panel(console, data.get("message", ""), "error", "red")
    elif step.kind == "tool_call":
        _call(console, step.name, data)
    elif step.name == "web_search":
        _search_result(console, data)
    elif step.name == "propose":  # the proposal is shown whole; a refusal is news
        if "error" in data:
            _panel(console, data["error"], "propose refused", "red")
    elif step.name == "plan":  # the call has shown it; only a refusal is news
        if "error" in data:
            _panel(console, data["error"], "plan refused", "red")
        elif "warning" in data:
            say(console, str(data["warning"]))
    else:
        _result(console, step.name, data)


def _call(console: Console, name: str, args: dict) -> None:
    if name == "plan":
        _panel(console, _plan(args), "plan", "cyan")
        return
    if name == "web_search":
        say(console, _searching(args))
        return
    if name == "propose":
        return
    key, language = _LANGUAGES.get(name, ("", ""))
    if key in args:
        _panel(console, _code(args[key], language), name, "blue")
    else:
        _panel(console, _fields(args), name, "blue")


def _plan(args: dict) -> str:
    """The understanding and the numbered steps. The model may send any types."""
    steps = args.get("steps", [])
    if not isinstance(steps, list):
        steps = [steps]
    done = args.get("done", 0)
    if not isinstance(done, int):
        done = 0
    lines = [str(args.get("understanding", "")), ""]
    for number, step in enumerate(steps, 1):
        mark = "x" if number <= done else " "
        lines.append(f"{number}. [{mark}] {step}")
    return "\n".join(lines)


def _short(text: object, limit: int) -> str:
    """One line of at most ``limit`` characters."""
    line = " ".join(str(text).split())
    return line if len(line) <= limit else line[: limit - 3] + "..."


def _searching(args: dict) -> str:
    """The queries on one line. The model may send any types."""
    queries = args.get("queries", [])
    if not isinstance(queries, list):
        queries = [queries]
    shown = " | ".join(_short(query, _QUERY_CHARS) for query in queries)
    return _short(f"searching the web: {shown}", _LINE_CHARS)


def _search_result(console: Console, data: dict) -> None:
    """Nothing if it worked: the agent has the results. Else why it did not."""
    failed = data.get("failed", [])
    notes = [failed] if isinstance(failed, str) else list(failed or [])
    if data.get("error"):
        notes.insert(0, data["error"])
    for note in notes:
        say(console, f"search failed: {_short(note, _NOTE_CHARS)}")


def _fields(data: dict) -> str:
    return "\n".join(f"{key}: {value}" for key, value in data.items())


def _result(console: Console, name: str, data: dict) -> None:
    if not _RESULT_KEYS & data.keys():
        _panel(console, _fields(data), f"{name} result", "green")
        return
    output, error = data.get("output"), data.get("error")
    if output:
        _panel(console, output, "output", "green")
    if error:
        _panel(console, error, "error", "red")
    notes = []
    if data.get("exit_code"):
        notes.append(f"exit code {data['exit_code']}")
    if data.get("timed_out"):
        notes.append("timed out")
    if data.get("restarted"):
        notes.append("the interpreter restarted: its variables are gone")
    if not output and not error:
        notes.append("(no output)")
    for note in notes:
        say(console, note)


def _searches(count: int) -> str:
    """`` · 3 searches``, or nothing if there were none."""
    return f" · {count} search{'' if count == 1 else 'es'}" if count else ""


def _counts(usage: Usage, cost: float | None) -> str:
    calls = f"{usage.calls} call{'' if usage.calls == 1 else 's'}"
    tokens = f"{format_tokens(usage.prompt)} in / {format_tokens(usage.output)} out"
    return f"{calls} · {tokens} · {format_cost(cost)}"


def render_turn(
    console: Console,
    usage: Usage,
    cost: float | None,
    seconds: float,
    estimate: Estimate | None = None,
    searches: int = 0,
) -> None:
    """What one turn used, and what the plan said it would. Numbers only."""
    line = f"used: {_counts(usage, cost)} · {format_duration(seconds)}"
    line += _searches(searches)
    if estimate is not None:
        calls, price = f"~{estimate.calls} calls", _approx_cost(estimate.cost)
        line += f" · estimate was {calls}, {price}"
    say(console, line)


def _approx_cost(cost: float | None) -> str:
    shown = format_cost(cost)
    return shown if cost is None or shown.startswith("<") else f"~{shown}"


def _approx_tokens(count: int) -> str:
    return f"~{count}" if count < 1000 else f"~{round(count / 1000)}k"


def _approx_time(seconds: float) -> str:
    return f"~{round(seconds)} s" if seconds < 60 else f"~{seconds / 60:.1f} min"


def render_estimate(console: Console, estimate: Estimate) -> None:
    """What a plan will use, guessed. Time is a low guess: commands are not in it."""
    source = (
        "rough"
        if estimate.past_turns < ROUGH_BELOW
        else f"from {estimate.past_turns} past turns"
    )
    tokens = (
        f"{_approx_tokens(estimate.prompt)} in / {_approx_tokens(estimate.output)} out"
    )
    say(
        console,
        f"estimate: ~{estimate.calls} calls · {tokens}"
        f" · {_approx_cost(estimate.cost)} · {_approx_time(estimate.seconds)}"
        f" ({source})",
    )


def render_current_plan(console: Console, text: str) -> None:
    """The plan kept across messages, as ``PlanState.text`` has it, or none."""
    if text:
        _panel(console, text, "plan", "blue")
    else:
        say(console, "no plan yet")


def render_totals(
    console: Console, usage: Usage, cost: float | None, turns: int, searches: int = 0
) -> None:
    """What the chat has used so far. Numbers only."""
    noun = "turn" if turns == 1 else "turns"
    line = f"session: {turns} {noun} · {_counts(usage, cost)}{_searches(searches)}"
    say(console, line)


def render_diff(console: Console, diff: str) -> None:
    """``diff`` as ``diff_text`` made it, which has escaped it already."""
    shown = Syntax(diff, "diff", theme=_THEME, word_wrap=True)
    console.print(Panel(shown, title=Text("diff")))


def render_changes(console: Console, changes: list[Change]) -> None:
    for change in changes:
        say(console, f"  {change.kind:8} {change.path}")


def render_applied(console: Console, result: ApplyResult) -> None:
    if result.conflicts:
        say(console, "nothing was written: you changed these since the copy was made:")
        for path in result.conflicts:
            say(console, f"  {path}")
    for path in result.written:
        say(console, f"written: {path}")
    for path in result.blocked:
        say(console, f"blocked, never written: {path}")
