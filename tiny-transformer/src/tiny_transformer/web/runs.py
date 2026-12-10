"""Run the model for the page: check the request, run it, build the JSON payload.

Blocks and heads are numbered from 1 in requests and in the payload. They are
turned into the model's 0-based numbers once, in `to_switches`.
"""

from dataclasses import dataclass
from typing import Literal

import torch

from tiny_transformer.model.generate import (
    END_ID,
    generate,
    pick_random,
    pick_top,
    with_temperature,
)
from tiny_transformer.model.gpt import TinyGPT
from tiny_transformer.model.switches import Switches
from tiny_transformer.model.tokenizer import PromptError, Tokenizer
from tiny_transformer.model.trace import Trace
from tiny_transformer.web.payload import DECIMALS, rounded, top_words

WARNING_WORDS = 7
"""From this many words on, the prompt reaches place rows that were never trained."""
WARNING = (
    "Prompts of 7 or more words are guesswork: the model was never trained on "
    "position rows 6 to 15, so what it says about them is not learned."
)


class RunError(ValueError):
    """The request cannot be run. The message is safe to show on the page."""

    def __init__(self, message: str, unknown_words: list[str] | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.unknown_words = unknown_words if unknown_words is not None else []


@dataclass(frozen=True)
class RunOptions:
    """What the page asks for. Blocks and heads are numbered from 1."""

    prompt: str
    heads_off: list[tuple[int, int]]
    """Pairs of (block, head) to silence."""
    blocks_off: list[int]
    """Blocks to skip."""
    temperature: float = 1.0
    seed: int = 0


def encode_prompt(model: TinyGPT, tokenizer: Tokenizer, prompt: str) -> list[int]:
    """Turn the prompt into ids, or raise RunError saying why it cannot be used."""
    try:
        return tokenizer.encode(prompt, limit=model.config.context - 1)
    except PromptError as error:
        raise RunError(str(error), unknown_words=error.unknown) from error


def to_switches(model: TinyGPT, options: RunOptions) -> Switches:
    """Check the 1-based numbers and turn them into the model's 0-based Switches."""
    blocks, heads = model.config.blocks, model.config.heads

    def check_block(number: int) -> None:
        if not 1 <= number <= blocks:
            raise RunError(
                f"Block {number} does not exist. Blocks are numbered 1 to {blocks}."
            )

    def check_head(number: int) -> None:
        if not 1 <= number <= heads:
            raise RunError(
                f"Head {number} does not exist. Heads are numbered 1 to {heads}."
            )

    for block, head in options.heads_off:
        check_block(block)
        check_head(head)
    for block in options.blocks_off:
        check_block(block)
    return Switches(
        heads_off=frozenset((block - 1, head - 1) for block, head in options.heads_off),
        blocks_off=frozenset(block - 1 for block in options.blocks_off),
    )


def check_temperature(temperature: float) -> None:
    """Raise RunError unless the temperature is a number above 0."""
    if not temperature > 0 or temperature == float("inf"):  # also catches NaN
        raise RunError("Temperature must be above 0.")


def run_prompt(model: TinyGPT, tokenizer: Tokenizer, options: RunOptions) -> dict:
    """Run one pass with a trace, and return everything the page shows."""
    ids = encode_prompt(model, tokenizer, options.prompt)
    switches = to_switches(model, options)
    check_temperature(options.temperature)

    trace = Trace()
    with torch.no_grad():
        model(torch.tensor([ids]), trace=trace, switches=switches)
        probs = with_temperature(trace.scores, options.temperature)  # (vocab,)
        generator = torch.Generator().manual_seed(options.seed)
        random_id = pick_random(probs, generator)
    likeliest_id = pick_top(probs)

    blocks = []
    for number, block in enumerate(trace.blocks):
        blocks.append(
            {
                "number": number + 1,
                "skipped": number in switches.blocks_off,
                "heads_off": sorted(
                    head + 1 for off, head in switches.heads_off if off == number
                ),
                "query": rounded(block.query),
                "key": rounded(block.key),
                "value": rounded(block.value),
                "attention": rounded(block.attention),
                "attention_added": rounded(block.attention_added),
                "pattern_strengths": rounded(block.pattern_strengths),
                "feed_forward_added": rounded(block.feed_forward),
                "guesses_after_attention": [
                    top_words(row, tokenizer) for row in block.guesses_after_attention
                ],
                "guesses_after_block": [
                    top_words(row, tokenizer) for row in block.guesses_after_block
                ],
            }
        )

    return {
        "prompt": tokenizer.decode(ids),
        "words": [tokenizer.words[number] for number in ids],
        "ids": ids,
        "warning": WARNING if len(ids) >= WARNING_WORDS else None,
        "embedding": {
            "token_rows": rounded(trace.token_rows),
            "position_rows": rounded(trace.position_rows),
            "summed": rounded(trace.embedding),
        },
        "blocks": blocks,
        "final": {
            "temperature": options.temperature,
            "seed": options.seed,
            "top": top_words(probs, tokenizer),
            "likeliest": tokenizer.words[likeliest_id],
            "random_pick": tokenizer.words[random_id],
        },
    }


def generate_words(
    model: TinyGPT,
    tokenizer: Tokenizer,
    options: RunOptions,
    words: int,
    picker: Literal["likeliest", "random"],
) -> dict:
    """Continue the prompt for up to `words` words, and return each step.

    "likeliest" always takes the top word, at temperature 1. "random" draws from
    the probabilities at the requested temperature, with one seeded generator for
    the whole request. `words` is capped at the room left in the context.
    """
    ids = encode_prompt(model, tokenizer, options.prompt)
    switches = to_switches(model, options)
    check_temperature(options.temperature)

    room = model.config.context - len(ids)
    if picker == "random":
        generator = torch.Generator().manual_seed(options.seed)

        def pick(probs: torch.Tensor) -> int:
            return pick_random(probs, generator)

        temperature = options.temperature
    else:
        pick = pick_top
        temperature = 1.0

    answer = generate(
        model,
        ids,
        pick=pick,
        temperature=temperature,
        switches=switches,
        max_words=max(0, min(words, room)),
    )
    spoken = [step.token_id for step in answer if step.token_id != END_ID]
    return {
        "prompt": tokenizer.decode(ids),
        "steps": [
            {
                "word": tokenizer.words[step.token_id],
                "probability": round(step.probability, DECIMALS),
                "top": top_words(step.probs, tokenizer),
                "cached_tokens": step.cached_tokens,
                "cache_bytes": step.cache_bytes,
            }
            for step in answer
        ],
        "text": tokenizer.decode(ids + spoken),
    }
