"""The estimate of a plan: its arithmetic, and what is learned from past turns."""

import json
from pathlib import Path

import pytest

from harness.metering.estimate import (
    History,
    estimate,
    load_history,
    open_steps,
)
from harness.metering.pricing import Price, cost
from harness.metering.usage import Usage

PRICE = Price(prompt=1e-6, completion=2e-6, cache_read=1e-7)


def test_four_steps_with_the_defaults_by_hand() -> None:
    # 4 steps x 1.75 = 7 calls. Call i sends 1500 + 250 i tokens, i = 1..7:
    # 7 x 1500 + 250 x (1 + ... + 7) = 10,500 + 250 x 28 = 17,500.
    got = estimate(4, 1500, None, PRICE)

    assert got.calls == 7
    assert got.prompt == 17_500
    assert got.output == 840  # 7 x 120
    assert got.seconds == pytest.approx(17.5)  # 7 x 2.5
    # 80% of the input is cached: 3,500 x 1e-6 + 14,000 x 1e-7 + 840 x 2e-6.
    assert got.cost == pytest.approx(0.00658)
    assert got.past_turns == 0


def test_a_bigger_chat_so_far_costs_every_call_more() -> None:
    small = estimate(2, 1500, None, None)
    big = estimate(2, 11_500, None, None)

    # 3.5 calls, each sends 10,000 more tokens.
    assert big.prompt - small.prompt == 35_000


def test_one_step_is_a_fraction_of_the_calls() -> None:
    # 1.75 calls: 1.75 x 1500 + 250 x 1.75 x 2.75 / 2 = 2625 + 601.5625.
    got = estimate(1, 1500, None, None)

    assert got.prompt == 3_227
    assert got.calls == 2  # shown whole


def test_without_a_price_there_is_no_cost() -> None:
    assert estimate(3, 1500, None, None).cost is None


def test_history_replaces_the_defaults() -> None:
    history = History(
        past_turns=6, calls_per_step=1.0, output_per_call=100.0, seconds_per_call=1.0
    )

    got = estimate(4, 1500, history, None)

    # 4 calls: 4 x 1500 + 250 x 10 = 8,500.
    assert (got.calls, got.prompt, got.output) == (4, 8_500, 400)
    assert got.seconds == pytest.approx(4.0)
    assert got.past_turns == 6


@pytest.mark.parametrize(
    ("args", "open_"),
    [
        ({"understanding": "u", "steps": ["a", "b", "c"], "done": 0}, 3),
        ({"understanding": "u", "steps": ["a", "b", "c"]}, 3),
        ({"understanding": "u", "steps": ["a", "b", "c"], "done": 2}, 1),
        ({"understanding": "u", "steps": ["a", "b"], "done": 2}, None),
        ({"understanding": "u", "steps": ["a"], "done": 5}, None),
        ({"understanding": "u", "steps": ["a"], "done": True}, None),
        ({"understanding": "u", "steps": []}, None),
        ({"understanding": "u", "steps": "abc"}, None),
        ({"understanding": "u", "steps": ["a", ""]}, None),
        ({"understanding": " ", "steps": ["a"]}, None),
        ({"steps": ["a"]}, None),
    ],
)
def test_open_steps_are_those_not_done_or_none_if_the_plan_is_refused(
    args: dict, open_: int | None
) -> None:
    assert open_steps(args) == open_


def write(folder: Path, name: str, *records: object) -> None:
    folder.mkdir(exist_ok=True)
    lines = [r if isinstance(r, str) else json.dumps(r) for r in records]
    (folder / name).write_text("\n".join(lines) + "\n", "utf-8")


def turn(calls: int, output: int, seconds: float, steps: int, **extra: object) -> dict:
    data = {
        "calls": calls,
        "prompt": 1000,
        "output": output,
        "cached": 0,
        "cost": None,
        "seconds": seconds,
        "planned_steps": steps,
        **extra,
    }
    return {"time": "t", "kind": "turn", "name": "", "data": data}


def test_the_defaults_come_near_the_one_real_run() -> None:
    # The run: 4 steps, 7 calls, 14,608 in (12,288 cached), 757 out, $0.001678.
    parasail = Price(prompt=0.30e-6, completion=1.20e-6, cache_read=0.006e-6)
    real = Usage(calls=7, prompt=14_608, output=757, cached=12_288)
    assert cost(parasail, real) == pytest.approx(0.001678, abs=1e-6)

    # By hand: 7 calls, 7 x 1500 + 250 x 28 = 17,500 in, 7 x 120 = 840 out,
    # 14,000 cached at 0.006e-6 + 3,500 fresh at 0.30e-6 + 840 x 1.20e-6.
    by_hand = 14_000 * 0.006e-6 + 3_500 * 0.30e-6 + 840 * 1.20e-6
    got = estimate(4, 1500, None, parasail)

    assert (got.calls, got.prompt, got.output) == (7, 17_500, 840)
    assert got.cost == pytest.approx(by_hand)  # 0.002142
    assert got.prompt / 14_608 < 1.5
    assert got.output / 757 < 1.5
    assert got.cost is not None and got.cost / 0.001678 < 1.5


def test_learned_history_gives_the_input_and_the_cached_share() -> None:
    history = History(
        past_turns=3,
        calls_per_step=2.0,
        output_per_call=100.0,
        seconds_per_call=1.0,
        prompt_per_call=2_000.0,
        cached_share=0.75,
    )

    got = estimate(3, 99_999, history, PRICE)  # the chat so far no longer matters

    # 6 calls x 2,000 = 12,000 in, 9,000 of them cached: 3,000 x 1e-6 +
    # 9,000 x 1e-7 + 600 x 2e-6.
    assert (got.calls, got.prompt, got.output) == (6, 12_000, 600)
    assert got.cost == pytest.approx(0.0051)


def test_the_history_is_the_average_per_planned_step(tmp_path: Path) -> None:
    write(tmp_path, "a.jsonl", turn(4, 400, 10, 2), {"kind": "user", "data": {}})
    write(tmp_path, "b.jsonl", turn(8, 1200, 20, 2), turn(5, 500, 5, 0))

    history = load_history(tmp_path)

    assert history is not None
    assert history.past_turns == 2  # the turn with no plan is not counted
    assert history.calls_per_step == pytest.approx(3.0)  # 12 calls / 4 steps
    assert history.output_per_call == pytest.approx(1600 / 12)
    assert history.seconds_per_call == pytest.approx(30 / 12)
    assert history.prompt_per_call == pytest.approx(2000 / 12)  # 1000 in each turn
    assert history.cached_share == 0


def test_the_cached_share_and_input_per_call_are_learned(tmp_path: Path) -> None:
    write(
        tmp_path,
        "a.jsonl",
        turn(4, 400, 10, 2, prompt=8_000, cached=6_000),
        turn(8, 1200, 20, 2, prompt=16_000, cached=14_000),
        turn(3, 90, 3, 1, prompt=500, cached=900),  # more cached than sent: corrupt
    )

    history = load_history(tmp_path)

    assert history is not None
    assert history.past_turns == 2
    assert history.prompt_per_call == pytest.approx(24_000 / 12)
    assert history.cached_share == pytest.approx(20_000 / 24_000)


def test_no_folder_or_no_turns_is_no_history(tmp_path: Path) -> None:
    assert load_history(tmp_path / "missing") is None
    assert load_history(tmp_path) is None
    write(tmp_path, "a.jsonl", {"kind": "user", "data": {}}, turn(5, 5, 5, 0))
    assert load_history(tmp_path) is None


def test_bad_lines_and_files_are_skipped_silently(tmp_path: Path) -> None:
    broken = {"kind": "turn", "data": {"calls": "many", "planned_steps": 2}}
    write(
        tmp_path,
        "a.jsonl",
        "not json",
        "[1, 2]",
        '{"kind": "turn"}',
        '{"kind": "turn", "data": 5}',
        broken,
        {"kind": "turn", "data": {"calls": 0, "planned_steps": 1}},
        turn(2, 100, 4, 1),
    )
    (tmp_path / "b.jsonl").write_bytes(b"\xff\xfe\x00 not utf-8\n")
    (tmp_path / "c.jsonl").mkdir()  # not a file

    history = load_history(tmp_path)

    assert history is not None
    assert history.past_turns == 1
    assert history.calls_per_step == pytest.approx(2.0)


def test_only_the_latest_fifty_files_are_read(tmp_path: Path) -> None:
    for number in range(55):  # the file names sort by time, like the trace's
        write(tmp_path, f"2026{number:04d}.jsonl", turn(2, 100, 4, 1))

    history = load_history(tmp_path)

    assert history is not None
    assert history.past_turns == 50


def test_a_continued_plan_divides_by_the_steps_that_were_open(tmp_path: Path) -> None:
    # A 6-step plan at done=3: 3 steps' work was 6 calls, not 12.
    write(tmp_path, "a.jsonl", turn(6, 600, 12, 6, open_steps=3, status="done"))

    history = load_history(tmp_path)

    assert history is not None
    assert history.calls_per_step == pytest.approx(2.0)


def test_only_done_turns_teach_and_old_records_count(tmp_path: Path) -> None:
    write(
        tmp_path,
        "a.jsonl",
        turn(2, 100, 4, 8, open_steps=8, status="interrupted"),
        turn(2, 100, 4, 8, open_steps=8, status="failed"),
        turn(30, 100, 4, 8, open_steps=8, status="limit"),
        turn(4, 100, 4, 2),  # written by an older version: no status
        turn(6, 100, 4, 2, status="done"),
    )

    history = load_history(tmp_path)

    assert history is not None
    assert history.past_turns == 2
    assert history.calls_per_step == pytest.approx(2.5)  # 10 calls / 4 steps


def raw_turn(calls: str, steps: str, output: str, seconds: str) -> str:
    """A turn line with numbers JSON does not allow in a strict reader."""
    data = f'"calls": {calls}, "planned_steps": {steps}, "prompt": 9, "cached": 1, '
    data += f'"output": {output}, "seconds": {seconds}'
    return '{"kind": "turn", "data": {' + data + "}}"


def test_a_corrupt_trace_gives_no_history_and_never_raises(tmp_path: Path) -> None:
    big = "9" * 400
    write(
        tmp_path,
        "a.jsonl",
        raw_turn("Infinity", "2", "1", "1"),
        raw_turn("2", "2", "NaN", "1"),
        raw_turn("2", "2", "1", "-Infinity"),
        raw_turn(big, "2", "1", "1"),
        raw_turn("2", big, "1", "1"),
        raw_turn("2", "2", big, "1"),
        raw_turn("2", "2", "1", big),
    )

    assert load_history(tmp_path) is None


def test_good_turns_survive_the_corrupt_ones(tmp_path: Path) -> None:
    bad = '{"kind": "turn", "data": {"calls": Infinity, "planned_steps": 1}}'
    write(tmp_path, "a.jsonl", bad, turn(3, 30, 3, 1))

    history = load_history(tmp_path)

    assert history is not None
    assert history.calls_per_step == pytest.approx(3.0)


def test_the_estimate_is_safe_against_non_finite_history() -> None:
    history = History(
        past_turns=3,
        calls_per_step=float("inf"),
        output_per_call=float("nan"),
        seconds_per_call=float("inf"),
        prompt_per_call=float("nan"),
        cached_share=7.0,
    )

    got = estimate(4, 1500, history, None)

    assert (got.calls, got.prompt, got.output) == (7, 17_500, 840)
    assert got.seconds == pytest.approx(17.5)


def test_turns_with_and_without_the_searches_field_both_load(tmp_path: Path) -> None:
    write(tmp_path, "a.jsonl", turn(4, 400, 10, 2), turn(4, 400, 10, 2, searches=5))

    history = load_history(tmp_path)

    assert history is not None
    assert history.past_turns == 2
