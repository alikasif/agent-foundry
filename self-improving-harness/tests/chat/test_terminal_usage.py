"""What each turn used: the line after it, the trace, and /usage."""

import json
from pathlib import Path

import pytest

from harness.agent.session import Step
from harness.metering.estimate import load_history
from harness.metering.pricing import Price
from tests.chat.fakes import FakeSessions, Turn, chat_with
from tests.chat.test_terminal import raises

PRICE = Price(prompt=1e-6, completion=2e-6, cache_read=1e-7)


def used(prompt: int, output: int, cached: int = 0) -> Step:
    return Step("usage", "", {"prompt": prompt, "output": output, "cached": cached})


def plan(*steps: str) -> Step:
    args = {"understanding": "u", "steps": list(steps), "done": 0}
    return Step("tool_call", "plan", args)


def records(folder: Path) -> list[dict]:
    path = folder.parent / "trace.jsonl"
    return [json.loads(line) for line in path.read_text("utf-8").splitlines()]


def turns(folder: Path) -> list[dict]:
    return [r for r in records(folder) if r["kind"] == "turn"]


def test_a_turn_ends_with_what_it_used(source: Path, folder: Path) -> None:
    steps = [used(1000, 100), plan("a", "b", "c"), used(2000, 200, 1000)]
    sessions = FakeSessions(source, folder, steps=steps)

    out, _ = chat_with(sessions, "go", price=PRICE)

    # 2000 fresh x 1e-6 + 1000 cached x 1e-7 + 300 x 2e-6 = 0.0027
    assert "used: 2 calls · 3,000 in / 300 out · $0.003 · 0s" in out
    assert "usage" not in out.replace("used:", "")  # the steps themselves are silent
    (turn,) = turns(folder)
    data = turn["data"]
    assert data["seconds"] == pytest.approx(0, abs=2)
    del data["seconds"]
    assert data == {
        "calls": 2,
        "prompt": 3000,
        "output": 300,
        "cached": 1000,
        "cost": pytest.approx(0.0027),
        "searches": 0,
        "planned_steps": 3,
        "open_steps": 3,
        "status": "done",
    }


def test_usage_steps_are_traced_like_other_steps(source: Path, folder: Path) -> None:
    sessions = FakeSessions(source, folder, steps=[used(5, 6, 1)])

    chat_with(sessions, "go")

    kinds = [r["kind"] for r in records(folder)]
    assert kinds == ["user", "usage", "text", "turn"]
    assert records(folder)[1]["data"] == {"prompt": 5, "output": 6, "cached": 1}


def test_without_a_price_the_dollars_are_unknown(source: Path, folder: Path) -> None:
    sessions = FakeSessions(source, folder, steps=[used(10, 2)])

    out, _ = chat_with(sessions, "go")

    assert "used: 1 call · 10 in / 2 out · $? · 0s" in out
    assert turns(folder)[0]["data"]["cost"] is None


def test_the_plan_count_is_that_of_the_last_plan_call_of_the_turn(
    source: Path, folder: Path
) -> None:
    sessions = FakeSessions(source, folder, steps=[plan("a", "b", "c"), plan("a", "b")])

    chat_with(sessions, "go")

    assert turns(folder)[0]["data"]["planned_steps"] == 2


def test_a_turn_without_a_plan_call_plans_no_steps(source: Path, folder: Path) -> None:
    chat_with(FakeSessions(source, folder), "go")

    assert turns(folder)[0]["data"]["planned_steps"] == 0


@pytest.mark.parametrize(
    ("error", "said"),
    [
        (KeyboardInterrupt(), "interrupted"),
        (ValueError("odd"), "the turn failed"),
    ],
    ids=["interrupted", "failed"],
)
def test_a_turn_that_ends_early_still_reports_what_it_used(
    source: Path, folder: Path, error: BaseException, said: str
) -> None:
    turn: Turn = raises(error)
    sessions = FakeSessions(source, folder, turn, steps=[used(10, 2)])

    out, _ = chat_with(sessions, "bad")

    assert said in out
    assert "used: 1 call · 10 in / 2 out · $? · 0s" in out
    assert len(turns(folder)) == 1


def test_a_continued_plan_records_the_steps_that_were_open(
    source: Path, folder: Path
) -> None:
    args = {"understanding": "u", "steps": list("abcdef"), "done": 3}
    sessions = FakeSessions(source, folder, steps=[Step("tool_call", "plan", args)])

    chat_with(sessions, "go")

    data = turns(folder)[0]["data"]
    assert (data["planned_steps"], data["open_steps"]) == (6, 3)


def test_the_open_steps_are_those_of_the_first_valid_plan(
    source: Path, folder: Path
) -> None:
    refused = Step("tool_call", "plan", {"understanding": "u", "steps": []})
    steps = [refused, plan("a", "b", "c", "d"), plan("a", "b")]
    sessions = FakeSessions(source, folder, steps=steps)

    chat_with(sessions, "go")

    data = turns(folder)[0]["data"]
    assert (data["planned_steps"], data["open_steps"]) == (2, 4)


def test_a_turn_without_a_valid_plan_has_no_open_steps(
    source: Path, folder: Path
) -> None:
    chat_with(FakeSessions(source, folder), "go")

    assert turns(folder)[0]["data"]["open_steps"] == 0


def error(message: str) -> Step:
    return Step("error", "", {"message": message})


@pytest.mark.parametrize(
    ("steps", "raised", "status"),
    [
        ([], None, "done"),
        ([], KeyboardInterrupt(), "interrupted"),
        ([], ValueError("odd"), "failed"),
        ([error("RuntimeError: boom")], None, "failed"),
        ([error("LlmCallsLimitExceededError: limit of 30")], None, "limit"),
    ],
    ids=["done", "interrupted", "failed", "error step", "call limit"],
)
def test_the_turn_record_says_how_the_turn_ended(
    source: Path,
    folder: Path,
    steps: list[Step],
    raised: BaseException | None,
    status: str,
) -> None:
    turn = raises(raised) if raised else None
    sessions = FakeSessions(source, folder, turn, steps=[used(10, 2), *steps])

    chat_with(sessions, "bad")

    assert turns(folder)[0]["data"]["status"] == status


def test_a_turn_that_did_not_end_well_teaches_nothing(
    source: Path, folder: Path
) -> None:
    sessions = FakeSessions(
        source, folder, raises(KeyboardInterrupt()), steps=[used(10, 2), plan("a", "b")]
    )

    chat_with(sessions, "bad")

    assert load_history(folder.parent) is None


def test_a_turn_that_ended_well_teaches(source: Path, folder: Path) -> None:
    sessions = FakeSessions(source, folder, steps=[used(10, 2), plan("a", "b")])

    chat_with(sessions, "go")

    history = load_history(folder.parent)
    assert history is not None
    assert history.calls_per_step == 0.5  # 1 call for 2 steps


def test_usage_command_shows_the_totals_and_the_turns(
    source: Path, folder: Path
) -> None:
    sessions = FakeSessions(source, folder, steps=[used(1000, 100)])

    out, _ = chat_with(sessions, "/usage", "one", "two", "/usage", price=PRICE)

    lines = [line for line in out.splitlines() if "session:" in line]
    assert lines[0].endswith("session: 0 turns · 0 calls · 0 in / 0 out · $0.000")
    assert lines[1].endswith("session: 2 turns · 2 calls · 2,000 in / 200 out · $0.002")
    assert sessions.opened[0].sent == ["one", "two"]


def test_help_lists_usage(source: Path, folder: Path) -> None:
    out, _ = chat_with(FakeSessions(source, folder), "/help")

    assert "/usage" in out
