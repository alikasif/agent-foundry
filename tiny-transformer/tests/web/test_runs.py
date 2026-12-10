import json

import pytest

from tiny_transformer.model.generate import generate
from tiny_transformer.model.gpt import TinyGPT
from tiny_transformer.model.tokenizer import Tokenizer
from tiny_transformer.web.runs import (
    WARNING_WORDS,
    RunError,
    RunOptions,
    generate_words,
    run_prompt,
)

POLAND = "the capital of poland is"
Loaded = tuple[TinyGPT, Tokenizer]


def probability_of(top: list[dict], word: str) -> float:
    return next((e["probability"] for e in top if e["word"] == word), 0.0)


def test_run_poland_top_is_warsaw(loaded: Loaded):
    model, tokenizer = loaded
    result = run_prompt(
        model, tokenizer, RunOptions(prompt=POLAND, heads_off=[], blocks_off=[])
    )
    assert result["final"]["likeliest"] == "warsaw"
    assert result["final"]["top"][0]["word"] == "warsaw"
    assert result["final"]["top"][0]["probability"] == pytest.approx(0.658, abs=0.01)
    assert result["words"] == POLAND.split()
    assert len(result["blocks"]) == 2
    assert result["warning"] is None


def test_run_head_off_uses_one_based_numbers(loaded: Loaded):
    model, tokenizer = loaded
    options = RunOptions(prompt=POLAND, heads_off=[(2, 1)], blocks_off=[])
    result = run_prompt(model, tokenizer, options)
    assert probability_of(result["final"]["top"], "warsaw") < 0.05
    assert result["blocks"][1]["heads_off"] == [1]
    assert result["blocks"][0]["heads_off"] == []
    assert result["blocks"][1]["skipped"] is False


def test_run_both_blocks_skipped_still_renders(loaded: Loaded):
    model, tokenizer = loaded
    options = RunOptions(prompt=POLAND, heads_off=[], blocks_off=[1, 2])
    result = run_prompt(model, tokenizer, options)
    assert len(result["blocks"]) == 2
    for block in result["blocks"]:
        assert block["skipped"] is True
        for key in ("attention_added", "feed_forward_added"):
            assert all(x == 0 for row in block[key] for x in row)
    assert len(result["final"]["top"]) == 5


def test_run_messy_prompt_same_as_clean(loaded: Loaded):
    model, tokenizer = loaded
    clean = run_prompt(model, tokenizer, RunOptions(POLAND, [], []))
    messy = run_prompt(
        model, tokenizer, RunOptions("  The Capital of POLAND is ", [], [])
    )
    assert messy["ids"] == clean["ids"]
    assert messy["final"] == clean["final"]


def test_run_warning_from_seven_words(loaded: Loaded):
    model, tokenizer = loaded
    six = " ".join(["the"] * (WARNING_WORDS - 1))
    seven = " ".join(["the"] * WARNING_WORDS)
    assert run_prompt(model, tokenizer, RunOptions(six, [], []))["warning"] is None
    warning = run_prompt(model, tokenizer, RunOptions(seven, [], []))["warning"]
    assert isinstance(warning, str)
    assert "7" in warning


def test_run_unknown_word(loaded: Loaded):
    model, tokenizer = loaded
    with pytest.raises(RunError) as error:
        run_prompt(model, tokenizer, RunOptions("the capital of mars is", [], []))
    assert error.value.unknown_words == ["mars"]
    assert "mars" in error.value.message


def test_run_rejects_bad_switches(loaded: Loaded):
    model, tokenizer = loaded

    def message(
        heads_off: list[tuple[int, int]] | None = None,
        blocks_off: list[int] | None = None,
    ) -> str:
        options = RunOptions(POLAND, heads_off or [], blocks_off or [])
        with pytest.raises(RunError) as error:
            run_prompt(model, tokenizer, options)
        assert error.value.unknown_words == []
        return error.value.message

    assert (
        message(blocks_off=[3]) == "Block 3 does not exist. Blocks are numbered 1 to 2."
    )
    assert (
        message(blocks_off=[0]) == "Block 0 does not exist. Blocks are numbered 1 to 2."
    )
    assert (
        message(heads_off=[(1, 3)])
        == "Head 3 does not exist. Heads are numbered 1 to 2."
    )
    assert (
        message(heads_off=[(3, 1)])
        == "Block 3 does not exist. Blocks are numbered 1 to 2."
    )


@pytest.mark.parametrize("temperature", [0, -1])
def test_run_rejects_bad_temperature(loaded: Loaded, temperature: float):
    model, tokenizer = loaded
    options = RunOptions(POLAND, [], [], temperature=temperature)
    with pytest.raises(RunError) as error:
        run_prompt(model, tokenizer, options)
    assert error.value.message == "Temperature must be above 0."
    with pytest.raises(RunError):
        generate_words(model, tokenizer, options, 3, "random")


def test_run_too_long(loaded: Loaded):
    model, tokenizer = loaded
    with pytest.raises(RunError):
        run_prompt(model, tokenizer, RunOptions(" ".join(["the"] * 16), [], []))


def test_generate_likeliest_matches_model_generate(loaded: Loaded):
    model, tokenizer = loaded
    result = generate_words(
        model, tokenizer, RunOptions(POLAND, [], []), 8, "likeliest"
    )
    ids = tokenizer.encode(POLAND)
    expected = generate(model, ids, max_words=8)
    assert [s["word"] for s in result["steps"]] == [
        tokenizer.words[t.token_id] for t in expected
    ]
    assert result["steps"][0]["word"] == "warsaw"
    assert all(len(s["top"]) == 5 for s in result["steps"])
    assert not result["text"].endswith("<end>")
    assert result["text"].startswith(POLAND)


def test_generate_random_repeatable(loaded: Loaded):
    model, tokenizer = loaded
    options = RunOptions(POLAND, [], [], temperature=1.5, seed=3)
    first = generate_words(model, tokenizer, options, 6, "random")
    second = generate_words(model, tokenizer, options, 6, "random")
    assert first["text"] == second["text"]


def test_generate_cache_bytes(loaded: Loaded):
    model, tokenizer = loaded
    result = generate_words(
        model, tokenizer, RunOptions(POLAND, [], []), 6, "likeliest"
    )
    assert len(result["steps"]) > 0
    for step in result["steps"]:
        assert step["cache_bytes"] == step["cached_tokens"] * 512


def test_generate_full_prompt_at_most_one_step(loaded: Loaded):
    model, tokenizer = loaded
    prompt = " ".join(["the"] * (model.config.context - 1))
    result = generate_words(
        model, tokenizer, RunOptions(prompt, [], []), 10, "likeliest"
    )
    assert len(result["steps"]) <= 1


def test_payload_is_json_and_rounded(loaded: Loaded):
    model, tokenizer = loaded
    result = run_prompt(model, tokenizer, RunOptions(POLAND, [(1, 2)], []))
    json.dumps(result)
    sample = result["blocks"][0]["attention"][0][-1][0]
    assert round(sample, 4) == sample
    value = result["embedding"]["summed"][0][0]
    assert round(value, 4) == value
    generated = generate_words(
        model, tokenizer, RunOptions(POLAND, [], []), 3, "likeliest"
    )
    json.dumps(generated)
