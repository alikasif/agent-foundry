import re

import pytest

from tiny_transformer.model.gpt import TinyGPT
from tiny_transformer.model.tokenizer import Tokenizer
from tiny_transformer.web.runs import RunOptions, run_prompt
from tiny_transformer.web.tour import TOUR, tour_json

POLAND = "the capital of poland is"
ALL_ON = {"heads_off": [], "blocks_off": []}
HEAD_OFF = {"heads_off": [[2, 1]], "blocks_off": [], "temperature": 1.0}
Loaded = tuple[TinyGPT, Tokenizer]


def run_with(loaded: Loaded, requires: dict) -> dict:
    model, tokenizer = loaded
    options = RunOptions(
        prompt=POLAND,
        heads_off=[(block, head) for block, head in requires["heads_off"]],
        blocks_off=list(requires["blocks_off"]),
        temperature=requires.get("temperature", 1.0),
    )
    return run_prompt(model, tokenizer, options)


def warsaw_in(top: list[dict]) -> float:
    """Warsaw's share in a top list, in percent."""
    for entry in top:
        if entry["word"] == "warsaw":
            return 100 * entry["probability"]
    pytest.fail("warsaw is not among the top words, so its share cannot be read")


def percentages(text: str) -> list[float]:
    return [float(number) for number in re.findall(r"(\d+(?:\.\d+)?)%", text)]


def note_text(step_id: str, requires: dict) -> str:
    step = next(step for step in TOUR if step.id == step_id)
    return next(note.text for note in step.notes if note.requires == requires)


def test_tour_order():
    assert [step.view for step in TOUR] == [
        "tokens",
        "embeddings",
        "qkv",
        "attention",
        "feed_forward",
        "guesses",
        "pick",
        "generate",
    ]


def test_tour_blocks_and_notes():
    blocks = {step.view: step.block for step in TOUR}
    assert blocks == {
        "tokens": None,
        "embeddings": None,
        "qkv": 1,
        "attention": 2,
        "feed_forward": 2,
        "guesses": None,
        "pick": None,
        "generate": None,
    }
    counts = {step.view: len(step.notes) for step in TOUR}
    assert counts["attention"] == 2
    assert counts["feed_forward"] == 1
    assert sum(counts.values()) == 3


def test_tour_captions_are_prompt_free():
    for step in TOUR:
        assert step.title and step.caption
        text = f"{step.title} {step.caption}".lower()
        assert "poland" not in text
        assert "warsaw" not in text


def test_attention_caption_says_each_row_adds_up():
    step = next(step for step in TOUR if step.id == "attention")
    assert "each row is one token looking back" in step.caption
    assert "shares in a row add up to 100%" in step.caption
    assert "one head add up" not in step.caption


def test_feed_forward_caption_points_at_the_before_and_after_lists():
    step = next(step for step in TOUR if step.id == "feed_forward")
    assert "before and after" in step.caption


def test_tour_json_shape():
    steps = tour_json()
    assert len(steps) == 8
    attention = next(step for step in steps if step["view"] == "attention")
    assert attention["action"] == {"heads_off": [[2, 1]], "blocks_off": []}
    assert [note["requires"] for note in attention["notes"]] == [
        ALL_ON,
        HEAD_OFF,
    ]
    assert steps[0]["notes"] == []
    assert steps[0]["action"] is None


def test_poland_head_attention_note(loaded: Loaded):
    text = note_text("attention", ALL_ON)
    assert "block 2 head 1" in text.lower()
    assert "last word" in text and "(bottom row)" in text
    assert "'is'" in text and "'poland'" in text
    result = run_with(loaded, ALL_ON)
    last_row = result["blocks"][1]["attention"][0][-1]  # block 2, head 1, last token
    assert last_row[result["words"].index("poland")] > 0.95


def test_poland_head_off_note(loaded: Loaded):
    requires = HEAD_OFF
    before, after = percentages(note_text("attention", requires))
    real_before = warsaw_in(run_with(loaded, ALL_ON)["final"]["top"])
    real_after = warsaw_in(run_with(loaded, requires)["final"]["top"])
    assert before == pytest.approx(real_before, abs=0.1)
    assert after == pytest.approx(real_after, abs=0.1)


def test_notes_read_from_final_guesses_pin_the_temperature():
    # The final guesses change with temperature, so the note must say which one.
    head_off = next(note for note in TOUR[3].notes if "falls" in note.text)
    assert head_off.requires["temperature"] == 1.0


def test_poland_feed_forward_note(loaded: Loaded):
    before, after = percentages(note_text("feed_forward", ALL_ON))
    block_two = run_with(loaded, ALL_ON)["blocks"][1]
    real_before = warsaw_in(block_two["guesses_after_attention"][-1])
    real_after = warsaw_in(block_two["guesses_after_block"][-1])
    assert before == pytest.approx(real_before, abs=0.1)
    assert after == pytest.approx(real_after, abs=0.1)


def test_poland_notes_match_the_model(loaded: Loaded):
    # Every percentage in every note is accounted for by one of the real values.
    all_on = run_with(loaded, ALL_ON)
    off = run_with(loaded, HEAD_OFF)
    block_two = all_on["blocks"][1]
    real = [
        warsaw_in(all_on["final"]["top"]),
        warsaw_in(off["final"]["top"]),
        warsaw_in(block_two["guesses_after_attention"][-1]),
    ]
    for step in TOUR:
        for note in step.notes:
            for number in percentages(note.text):
                assert any(number == pytest.approx(value, abs=0.1) for value in real)
