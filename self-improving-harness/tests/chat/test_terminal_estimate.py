"""The estimate shown under a plan, traced, and named in the turn's line."""

from pathlib import Path

import pytest

from harness.agent.session import Step
from harness.metering.estimate import History
from tests.chat.fakes import FakeSessions, chat_with
from tests.chat.test_terminal_usage import PRICE, records, used


def plan(*steps: str, done: int = 0) -> Step:
    args = {"understanding": "u", "steps": list(steps), "done": done}
    return Step("tool_call", "plan", args)


def estimates(folder: Path) -> list[dict]:
    return [r["data"] for r in records(folder) if r["kind"] == "estimate"]


def lines(out: str, start: str) -> list[str]:
    return [line for line in out.splitlines() if start in line]


def test_a_plan_is_followed_by_its_estimate(source: Path, folder: Path) -> None:
    sessions = FakeSessions(source, folder, steps=[plan("a", "b", "c", "d")])

    out, _ = chat_with(sessions, "go", price=PRICE)

    # 7 calls, 17,500 in, 840 out, 17.5 s: the hand sum of the metering tests.
    expected = "estimate: ~7 calls · ~18k in / ~840 out · ~$0.007 · ~18 s (rough)"
    (line,) = lines(out, "estimate:")
    assert line.endswith(expected)
    assert out.index("plan") < out.index("estimate:")
    assert estimates(folder) == [
        {
            "calls": 7,
            "prompt": 17_500,
            "output": 840,
            "cost": pytest.approx(0.00658),
            "seconds": pytest.approx(17.5),
            "steps": 4,
            "past_turns": 0,
        }
    ]
    kinds = [r["kind"] for r in records(folder)]
    assert kinds == ["user", "tool_call", "estimate", "text", "turn"]


def test_the_chat_so_far_is_the_latest_prompt_seen(source: Path, folder: Path) -> None:
    steps = [used(1000, 5), used(3000, 5), plan("a")]
    sessions = FakeSessions(source, folder, steps=steps)

    chat_with(sessions, "go")

    # 1.75 calls: 1.75 x 3000 + 250 x 1.75 x 2.75 / 2 = 5250 + 601.56
    assert estimates(folder)[0]["prompt"] == 5_852


def test_the_chat_so_far_is_kept_to_the_next_message(
    source: Path, folder: Path
) -> None:
    steps = [used(3000, 5), plan("a")]
    sessions = FakeSessions(source, folder, steps=steps)

    chat_with(sessions, "one", "two")

    first, second = estimates(folder)
    assert first["prompt"] == 5_852
    assert second["prompt"] == 5_852


def test_a_revised_plan_estimates_the_steps_still_open(
    source: Path, folder: Path
) -> None:
    steps = [plan("a", "b", "c", "d"), plan("a", "b", "c", "d", done=2)]
    sessions = FakeSessions(source, folder, steps=steps)

    out, _ = chat_with(sessions, "go", price=PRICE)

    assert [e["steps"] for e in estimates(folder)] == [4, 2]
    assert len(lines(out, "estimate:")) == 2
    # 3.5 calls: 3.5 x 1500 + 250 x 3.5 x 4.5 / 2 = 5250 + 1968.75
    assert estimates(folder)[1]["prompt"] == 7_219


@pytest.mark.parametrize(
    "args",
    [
        {"understanding": "u", "steps": [], "done": 0},
        {"understanding": "u", "steps": "abc"},
        {"understanding": "u", "steps": ["a"], "done": 3},
        {"steps": ["a"]},
        {"understanding": "u", "steps": ["a", "b"], "done": 2},
    ],
)
def test_a_plan_that_is_refused_has_no_estimate(
    source: Path, folder: Path, args: dict
) -> None:
    sessions = FakeSessions(source, folder, steps=[Step("tool_call", "plan", args)])

    out, _ = chat_with(sessions, "go")

    assert "estimate:" not in out
    assert estimates(folder) == []
    assert "estimate was" not in out


def test_the_turn_line_names_the_first_estimate(source: Path, folder: Path) -> None:
    steps = [plan("a", "b", "c", "d"), plan("a", "b", "c", "d", done=2)]
    sessions = FakeSessions(source, folder, steps=steps)

    out, _ = chat_with(sessions, "go", price=PRICE)

    (line,) = lines(out, "used:")
    assert line.endswith("estimate was ~7 calls, ~$0.007")


def test_the_next_turn_does_not_name_the_last_estimate(
    source: Path, folder: Path
) -> None:
    sessions = FakeSessions(source, folder, steps=[plan("a")])

    def no_plan_now() -> str:
        sessions.opened[0].steps.clear()
        return "two"

    out, script = chat_with(sessions, "one", no_plan_now)

    assert "estimate was" in script.seen[1]
    assert out.count("estimate was") == 1


def test_a_turn_without_a_plan_has_no_estimate_in_its_line(
    source: Path, folder: Path
) -> None:
    out, _ = chat_with(FakeSessions(source, folder), "go")

    assert "estimate" not in out


def test_the_history_given_to_the_chat_sets_the_numbers(
    source: Path, folder: Path
) -> None:
    history = History(
        past_turns=12, calls_per_step=1.0, output_per_call=100.0, seconds_per_call=1.0
    )
    sessions = FakeSessions(source, folder, steps=[plan("a", "b", "c", "d")])

    out, _ = chat_with(sessions, "go", history=history)

    # 4 calls: 4 x 1500 + 250 x 10 = 8,500 in; 400 out; 4 s
    (line,) = lines(out, "estimate:")
    assert line.endswith(
        "~4 calls · ~8k in / ~400 out · $? · ~4 s (from 12 past turns)"
    )
