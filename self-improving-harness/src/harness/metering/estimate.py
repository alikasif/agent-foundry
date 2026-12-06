"""A guess of what a plan will use, from defaults or from the turns before it.

Without history, call i of a turn re-sends the chat so far, so it sends
``context_now + i x growth`` tokens. For n calls the input is the sum of those,
which is ``n x context_now + growth x n x (n + 1) / 2``. With history, the input is
n calls x the average input of a past call. Time and output are linear in n, and a
share of the input is assumed to be read from the cache.

The defaults were calibrated on one real run (4 steps, 7 calls, 14,608 in of which
84% cached, 757 out, 18 s), so the estimate is rough. Slow commands and retries
are not predicted: it is a low guess.
"""

import json
import math
from dataclasses import dataclass
from pathlib import Path

from harness.metering.pricing import Price, cost
from harness.metering.usage import Usage

CALLS_PER_STEP = 1.75
GROWTH = 250  # tokens the chat grows by with every call
OUTPUT_PER_CALL = 120
CACHED_SHARE = 0.8  # of the input, read from the provider's cache
SECONDS_PER_CALL = 2.5
CONTEXT_NOW = 1_500  # when no call has been made yet
ROUGH_BELOW = 5  # turns of history; fewer than this and the label says rough
MAX_FILES = 50
# What a turn of a trace may hold. A record beyond these is corrupt, not learned.
_MAX_STEPS = 1_000
_MAX_CALLS = 100_000
_MAX_TOKENS = 10**10
_MAX_SECONDS = 10**7
_MAX_RATE = 10**9  # of a guess: calls per step, tokens per call, seconds per call


@dataclass(frozen=True)
class History:
    """What past turns averaged, per open step or per call.

    Without ``prompt_per_call`` the input is guessed from the growth of the chat.
    """

    past_turns: int
    calls_per_step: float
    output_per_call: float
    seconds_per_call: float
    prompt_per_call: float | None = None
    cached_share: float = CACHED_SHARE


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
    """What ``steps`` open steps will use."""
    calls_per_step, output_per_call, seconds_per_call = (
        CALLS_PER_STEP,
        OUTPUT_PER_CALL,
        SECONDS_PER_CALL,
    )
    prompt_per_call, share = None, CACHED_SHARE
    if history is not None and _usable(history):
        calls_per_step = history.calls_per_step
        output_per_call = history.output_per_call
        seconds_per_call = history.seconds_per_call
        prompt_per_call, share = history.prompt_per_call, history.cached_share
    calls = steps * calls_per_step  # a fraction: the sum below holds for it too
    if prompt_per_call is None:
        prompt = round(calls * context_now + GROWTH * calls * (calls + 1) / 2)
    else:
        prompt = round(calls * prompt_per_call)
    output = round(calls * output_per_call)
    usage = Usage(
        calls=round(calls), prompt=prompt, output=output, cached=round(share * prompt)
    )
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


def _finite(*values: float) -> bool:
    """Whether every value is a finite number a guess can be made from."""
    try:
        return all(math.isfinite(v) and 0 <= v <= _MAX_RATE for v in values)
    except (OverflowError, TypeError, ValueError):
        return False


def _usable(history: History) -> bool:
    """Whether the numbers of a history can be used for a guess."""
    rates = [history.calls_per_step, history.output_per_call, history.seconds_per_call]
    if history.prompt_per_call is not None:
        rates.append(history.prompt_per_call)
    return (
        _finite(*rates)
        and _finite(history.cached_share)
        and (history.cached_share <= 1)
    )


def load_history(folder: Path) -> History | None:
    """Average the ``turn`` records of the latest trace files. Never raises."""
    try:
        files = sorted(
            (path for path in folder.glob("*.jsonl") if path.is_file()),
            key=lambda path: path.name,
        )[-MAX_FILES:]
        turns = [t for path in files for t in _turns(path)]
        if not turns:
            return None
        steps = sum(t[0] for t in turns)
        calls = sum(t[1] for t in turns)
        prompt = sum(t[4] for t in turns)
        history = History(
            past_turns=len(turns),
            calls_per_step=calls / steps,
            output_per_call=sum(t[2] for t in turns) / calls,
            seconds_per_call=sum(t[3] for t in turns) / calls,
            prompt_per_call=prompt / calls if prompt > 0 else None,
            cached_share=sum(t[5] for t in turns) / prompt
            if prompt > 0
            else CACHED_SHARE,
        )
    except Exception:  # noqa: BLE001 - a bad trace must never stop the chat
        return None
    return history if _usable(history) else None


def _in_range(value: object, cap: int) -> bool:
    """A real number from 0 to ``cap``. NaN and infinity fail the comparison."""
    if isinstance(value, bool) or not isinstance(value, int | float):
        return False
    return 0 <= value <= cap and (isinstance(value, int) or math.isfinite(value))


def _turns(path: Path) -> list[tuple[int, int, int, float, int, int]]:
    """(steps, calls, output, seconds, prompt, cached) of each usable ``done`` turn.

    The steps are those still open when the turn's plan was made, or, for a record
    of an older version, all planned.
    """
    found = []
    try:
        lines = path.read_text("utf-8").splitlines()
    except (OSError, ValueError):
        return []
    for line in lines:
        try:
            record = json.loads(line)
            data = record["data"] if record["kind"] == "turn" else None
            if data is None or data.get("status", "done") != "done":
                continue
            row = (
                data.get("open_steps", data["planned_steps"]),
                data["calls"],
                data["output"],
                data["seconds"],
                data["prompt"],
                data["cached"],
            )
        except (ValueError, TypeError, KeyError, AttributeError):
            continue
        caps = (_MAX_STEPS, _MAX_CALLS, _MAX_TOKENS, _MAX_SECONDS)
        caps += (_MAX_TOKENS, _MAX_TOKENS)
        in_range = all(_in_range(v, cap) for v, cap in zip(row, caps, strict=True))
        if in_range and row[0] >= 1 and row[1] >= 1 and row[5] <= row[4]:
            found.append(row)
    return found
