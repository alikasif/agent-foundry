import re
from pathlib import Path

import pytest

from tiny_transformer.model.checkpoint import load_checkpoint
from tiny_transformer.model.generate import pick_top
from tiny_transformer.model.gpt import TinyGPT, probabilities
from tiny_transformer.model.tokenizer import PromptError, Tokenizer
from tiny_transformer.walkthrough.steps import (
    STEPS,
    Demo,
    make_demo,
    random_picks,
    run,
)

PROJECT = Path(__file__).parents[2]
SOURCE = PROJECT / "src" / "tiny_transformer"
CHECKPOINT = PROJECT / "checkpoints" / "tiny.pt"
LONGEST_WORD = "capital"
PROMPTS = [
    "the capital of poland is",
    "the",
    "warsaw is the capital of poland",
    " ".join([LONGEST_WORD] * 15),  # the longest prompt that fits
]
MAX_LINE = 88


@pytest.fixture(scope="module")
def loaded() -> tuple[TinyGPT, Tokenizer]:
    return load_checkpoint(CHECKPOINT)


def demo_for(loaded: tuple[TinyGPT, Tokenizer], prompt: str, seed: int = 0) -> Demo:
    model, tokenizer = loaded
    return make_demo(model, tokenizer, prompt, seed)


def show_all(demo: Demo) -> str:
    shown: list[str] = []
    run(demo, pause=lambda: None, show=shown.append)
    return "\n".join(shown)


@pytest.mark.parametrize("prompt", PROMPTS)
def test_all_steps_render(loaded: tuple[TinyGPT, Tokenizer], prompt: str):
    lines = show_all(demo_for(loaded, prompt)).splitlines()
    headers = [line for line in lines if re.match(r"STEP \d/8  ", line)]
    assert len(headers) == 8
    for number, header in enumerate(headers, start=1):
        assert header.startswith(f"STEP {number}/8  ")
    assert max(len(line) for line in lines) <= MAX_LINE


def test_code_references_exist():
    assert len(STEPS) == 8
    for step in STEPS:
        file_name, name = step.code.split(": ")
        text = (SOURCE / file_name).read_text(encoding="utf-8")
        *classes, function = name.split(".")
        for class_name in classes:
            assert f"class {class_name}" in text, step.code
        assert f"def {function}" in text, step.code


def test_random_picks_repeat_with_same_seed(loaded: tuple[TinyGPT, Tokenizer]):
    first = random_picks(demo_for(loaded, PROMPTS[0], seed=3))
    second = random_picks(demo_for(loaded, PROMPTS[0], seed=3))
    assert first == second
    assert len(first) == 5
    # Different seeds give different picks, so the seed is really used.
    seen = {tuple(random_picks(demo_for(loaded, PROMPTS[0], seed=s))) for s in range(8)}
    assert len(seen) > 1


def test_embedding_step_shows_the_sum(loaded: tuple[TinyGPT, Tokenizer]):
    demo = demo_for(loaded, PROMPTS[0])
    text = show_all(demo)
    first_sum = " ".join(f"{v:+.2f}" for v in demo.trace.embedding[0, :6].tolist())
    assert f"sum        {first_sum} ... (32 numbers)" in text


def test_claims_about_the_numbers_stay_true(loaded: tuple[TinyGPT, Tokenizer]):
    text = " ".join(show_all(demo_for(loaded, PROMPTS[0])).split())  # undo wrapping
    # Each head reads all the numbers of a token and makes a shorter row from them.
    assert "reads all 32 numbers" in text
    assert "makes rows of 16" in text
    # The model has only seen the first six places in training; do not claim more.
    assert "training moved them" not in text


def test_most_focused_line_needs_more_than_one_token(
    loaded: tuple[TinyGPT, Tokenizer],
):
    assert "Most focused" in show_all(demo_for(loaded, PROMPTS[0]))
    assert "Most focused" not in show_all(demo_for(loaded, "the"))


def test_run_waits_between_steps_but_not_after_the_last(
    loaded: tuple[TinyGPT, Tokenizer],
):
    waits: list[int] = []
    run(
        demo_for(loaded, PROMPTS[0]),
        pause=lambda: waits.append(1),
        show=lambda text: None,
    )
    assert len(waits) == 7


def test_numbers_on_screen_come_from_the_model(loaded: tuple[TinyGPT, Tokenizer]):
    demo = demo_for(loaded, PROMPTS[0])
    text = show_all(demo)
    probs = probabilities(demo.trace.scores)
    top_id = pick_top(probs)
    assert f"{probs[top_id].item():.1%}" in text
    assert demo.tokenizer.words[top_id] in text
    first_picks = [demo.tokenizer.words[i] for i in random_picks(demo)]
    assert "  ".join(first_picks) in text


def test_early_guesses_are_labelled_as_peeks(loaded: tuple[TinyGPT, Tokenizer]):
    text = show_all(demo_for(loaded, PROMPTS[0]))
    assert "what the model would say if it stopped here" in text
    assert "peek" in text


def test_vectors_show_six_numbers_then_the_count(loaded: tuple[TinyGPT, Tokenizer]):
    text = show_all(demo_for(loaded, PROMPTS[0]))
    assert re.search(r"(?:[+-]\d\.\d\d ){6}\.\.\. \(32 numbers\)", text)
    assert re.search(r"(?:[+-]\d\.\d\d ){6}\.\.\. \(16 numbers\)", text)


def test_answer_is_generated_to_the_end(loaded: tuple[TinyGPT, Tokenizer]):
    text = show_all(demo_for(loaded, PROMPTS[0]))
    assert "the capital of poland is warsaw <end>" in text


def test_prompt_that_does_not_fit_is_refused(loaded: tuple[TinyGPT, Tokenizer]):
    model, tokenizer = loaded
    with pytest.raises(PromptError, match="15"):
        make_demo(model, tokenizer, " ".join(["the"] * 16))
    make_demo(model, tokenizer, " ".join(["the"] * 15))  # the longest that fits
