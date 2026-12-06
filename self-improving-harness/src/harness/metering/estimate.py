"""A guess of what a plan will use, from defaults or from the turns before it.

Call i of a turn re-sends the chat so far, so it sends ``context_now + i x
growth`` tokens. For n calls the input is the sum of those, which is
``n x context_now + growth x n x (n + 1) / 2``. Time and output are linear in n.
Slow commands and retries are not predicted: the estimate is a low guess.
"""

import json
from dataclasses import dataclass
from pathlib import Path

from harness.metering.pricing import Price, cost
from harness.metering.usage import Usage

CALLS_PER_STEP = 1.75
GROWTH = 800  # tokens the chat grows by with every call
OUTPUT_PER_CALL = 250
SECONDS_PER_CALL = 2.5
CONTEXT_NOW = 1_500  # when no call has been made yet
ROUGH_BELOW = 5  # turns of history; fewer than this and the label says rough
MAX_FILES = 50


@dataclass(frozen=True)
class History:
    """What past turns averaged, per planned step or per call."""

    past_turns: int
    calls_per_step: float
    output_per_call: float
    seconds_per_call: float


@dataclass(frozen=True)
class Estimate:
    """``past_turns`` is 0 for the defaults."""

    calls: int
    prompt: int
    output: int
    cost: float | None
    seconds: float
    past_turns: int


def estimate(
    steps: int, context_now: int, history: History | None, price: Price | None
) -> Estimate:
    """What ``steps`` open steps will use. Cached tokens are not assumed."""
    calls_per_step = history.calls_per_step if history else CALLS_PER_STEP
    output_per_call = history.output_per_call if history else OUTPUT_PER_CALL
    seconds_per_call = history.seconds_per_call if history else SECONDS_PER_CALL
    calls = steps * calls_per_step  # a fraction: the sum below holds for it too
    prompt = round(calls * context_now + GROWTH * calls * (calls + 1) / 2)
    output = round(calls * output_per_call)
    usage = Usage(calls=round(calls), prompt=prompt, output=output)
    return Estimate(
        calls=max(1, round(calls)),
        prompt=prompt,
        output=output,
        cost=cost(price, usage),
        seconds=calls * seconds_per_call,
        past_turns=history.past_turns if history else 0,
    )


def open_steps(args: dict) -> int | None:
    """Steps of a ``plan`` call not done yet; None if the call is no valid plan.

    The same rules as the plan tool's, which a refused call fails.
    """
    steps, done = args.get("steps"), args.get("done", 0)
    text = args.get("understanding")
    if not isinstance(text, str) or not text.strip():
        return None
    if not isinstance(steps, list) or not steps:
        return None
    if not all(isinstance(s, str) and s.strip() for s in steps):
        return None
    if isinstance(done, bool) or not isinstance(done, int):
        return None
    if not 0 <= done < len(steps):  # all done leaves nothing to estimate
        return None
    return len(steps) - done


def load_history(folder: Path) -> History | None:
    """Average the ``turn`` records of the latest trace files. Never raises."""
    try:
        files = sorted(
            (path for path in folder.glob("*.jsonl") if path.is_file()),
            key=lambda path: path.name,
        )[-MAX_FILES:]
    except OSError:
        return None
    turns = [t for path in files for t in _turns(path)]
    if not turns:
        return None
    steps = sum(t[0] for t in turns)
    calls = sum(t[1] for t in turns)
    return History(
        past_turns=len(turns),
        calls_per_step=calls / steps,
        output_per_call=sum(t[2] for t in turns) / calls,
        seconds_per_call=sum(t[3] for t in turns) / calls,
    )


def _turns(path: Path) -> list[tuple[int, int, int, float]]:
    """(planned steps, calls, output, seconds) of each usable turn in a file."""
    found = []
    try:
        lines = path.read_text("utf-8").splitlines()
    except (OSError, ValueError):
        return []
    for line in lines:
        try:
            record = json.loads(line)
            data = record["data"] if record["kind"] == "turn" else None
            if data is None:
                continue
            row = (
                data["planned_steps"],
                data["calls"],
                data["output"],
                data["seconds"],
            )
        except (ValueError, TypeError, KeyError):
            continue
        numbers = all(
            isinstance(v, int | float) and not isinstance(v, bool) and v >= 0
            for v in row
        )
        if numbers and row[0] >= 1 and row[1] >= 1:
            found.append(row)
    return found
