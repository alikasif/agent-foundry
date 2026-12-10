"""Write an answer one token at a time, with or without the KV cache.

The model gives a score for every word. `generate` turns those scores into
probabilities, picks one word, adds it to the text, and goes around again.

The KV cache is what makes going around again cheap:
    with the cache     the first pass reads the whole prompt; after that, only the
                       newest token is fed in. The keys and values of the older
                       tokens are already in the cache.
    without the cache  every pass feeds in the whole text again, from the start.
Both give the same answer. Only the amount of work differs.
"""

import math
from collections.abc import Callable
from dataclasses import dataclass, field

import torch
from torch import Tensor

from tiny_transformer.model.gpt import BlockCache, TinyGPT, probabilities
from tiny_transformer.model.switches import Switches

END_ID = 0
"""The id of the end-of-text token. When the model picks it, the answer is over."""


def pick_top(probs: Tensor) -> int:
    """Pick the most likely word. The same text always gives the same answer."""
    best = probs.argmax()  # one number: the place of the biggest probability
    return int(best.item())


def pick_random(probs: Tensor, generator: torch.Generator) -> int:
    """Pick a word at random, a likely word more often than an unlikely one.

    The generator holds the dice, so the same seed gives the same picks.
    """
    drawn = torch.multinomial(probs, num_samples=1, generator=generator)  # (1,)
    return int(drawn.item())


def with_temperature(scores: Tensor, temperature: float) -> Tensor:
    """Turn scores into probabilities, after dividing them by the temperature.

    Below 1 the likely words get likelier (sharper); above 1 the odds even out.
    At exactly 1 this is the same as `probabilities`.
    """
    if not math.isfinite(temperature) or temperature <= 0:
        raise ValueError("temperature must be above 0")
    # Shift first, then divide: a tiny temperature would overflow `scores / T`.
    shifted = scores - scores.max()  # (vocab,) the biggest score is now 0
    scaled = torch.where(shifted == 0, shifted, shifted / temperature)  # (vocab,)
    return probabilities(scaled)


@dataclass(frozen=True)
class GeneratedToken:
    """One word of the answer, and what it cost to find it."""

    token_id: int
    probability: float
    """How likely the model thought this word was, from 0 to 1."""
    cached_tokens: int
    """How many tokens the cache holds after this pass. 0 without the cache."""
    cache_bytes: int
    """How much memory those keys and values take. 0 without the cache."""
    probs: Tensor = field(compare=False)
    """(vocab,) the probabilities this pick was made from."""


def cache_size(cache: list[BlockCache]) -> tuple[int, int]:
    """Count the tokens in the cache, and the bytes its tensors take."""
    first_keys, _ = cache[0]  # (batch, heads, seen, head_width)
    tokens = first_keys.shape[2]
    total_bytes = 0
    for keys, values in cache:
        total_bytes += keys.numel() * keys.element_size()
        total_bytes += values.numel() * values.element_size()
    return tokens, total_bytes


def generate(
    model: TinyGPT,
    ids: list[int],
    pick: Callable[[Tensor], int] = pick_top,
    use_cache: bool = True,
    temperature: float = 1.0,
    switches: Switches | None = None,
    max_words: int | None = None,
) -> list[GeneratedToken]:
    """Continue the prompt `ids`, one token at a time.

    Stops after the end token (id 0), after `max_words` words, or when the prompt
    plus the answer fills the context. The end token is part of the answer.
    `temperature` and `switches` are passed on unchanged to every pass.
    """
    text = list(ids)  # the prompt, then each word as it is picked
    answer: list[GeneratedToken] = []
    cache: list[BlockCache] | None = None

    with torch.no_grad():
        while len(text) < model.config.context:
            if max_words is not None and len(answer) >= max_words:
                break
            if cache is None:
                feed = text  # the first pass, or no cache: the whole text
            else:
                feed = text[-1:]  # with a cache: only the newest token
            feed_ids = torch.tensor([feed])  # (batch=1, tokens)

            scores, new_cache = model(feed_ids, cache=cache, switches=switches)
            # scores is (batch, tokens, vocab); the last token's row says what is next
            last_scores = scores[0, -1]  # (vocab,)
            probs = with_temperature(last_scores, temperature)  # (vocab,)
            token_id = pick(probs)

            cached_tokens = 0
            cache_bytes = 0
            if use_cache:
                # Keep the cache for the next pass. Without this, `cache` stays None
                # and the whole text is fed in again.
                cache = new_cache
                cached_tokens, cache_bytes = cache_size(new_cache)
            answer.append(
                GeneratedToken(
                    token_id=token_id,
                    probability=float(probs[token_id].item()),
                    cached_tokens=cached_tokens,
                    cache_bytes=cache_bytes,
                    probs=probs,
                )
            )

            text.append(token_id)
            if token_id == END_ID:
                break
    return answer
