"""A small GPT, laid out like GPT-2.

Every weight is a plain table (an nn.Parameter) and the math is written out with
`@`, so you can follow the numbers. PyTorch supplies the gradients, and one ready-made
function, GELU (see FeedForward).

Read it top to bottom. `TinyGPT.forward` at the end puts the pieces together.

Shape names used in the comments:
    batch     how many sentences go through at once
    tokens    how many tokens are fed in this call
    seen      how many tokens the cache already holds
    total     seen + tokens
    width     numbers per token (32)
    heads     attention heads per block (2)
    head_width  numbers per token inside one head (width / heads = 16)
    patterns  feed-forward patterns (128)
    vocab     number of words the model knows
"""

import math
from dataclasses import dataclass

import torch
from torch import Tensor, nn
from torch.nn import functional

from tiny_transformer.model.switches import Switches
from tiny_transformer.model.trace import BlockTrace, Trace

BlockCache = tuple[Tensor, Tensor]
"""Keys and values of one block, each (batch, heads, seen, head_width)."""


@dataclass(frozen=True)
class Config:
    """The size of the model. The defaults are the tiny model."""

    vocab_size: int
    width: int = 32
    blocks: int = 2
    heads: int = 2
    patterns: int = 128
    context: int = 16

    @property
    def head_width(self) -> int:
        """Numbers per token inside one head."""
        return self.width // self.heads


def new_table(*shape: int) -> nn.Parameter:
    """A table of weights to learn. Starts as small random numbers."""
    return nn.Parameter(torch.randn(*shape) * 0.02)


def new_bias(*shape: int) -> nn.Parameter:
    """A bias to learn. Starts at zero."""
    return nn.Parameter(torch.zeros(*shape))


def probabilities(scores: Tensor) -> Tensor:
    """Turn scores into probabilities that add up to 1 (softmax over the last dim).

    A score of -inf becomes a probability of exactly 0.
    """
    biggest = scores.max(dim=-1, keepdim=True).values  # (..., 1)
    shifted = scores - biggest  # (..., n), biggest is now 0, so exp cannot overflow
    powers = torch.exp(shifted)  # (..., n)
    sum_of_powers = powers.sum(dim=-1, keepdim=True)  # (..., 1)
    return powers / sum_of_powers  # (..., n)


class Norm(nn.Module):
    """Layer norm: shift each token's numbers to mean 0 and spread 1, then rescale."""

    def __init__(self, width: int) -> None:
        super().__init__()
        self.scale = nn.Parameter(torch.ones(width))  # (width,)
        self.shift = new_bias(width)  # (width,)

    def forward(self, x: Tensor) -> Tensor:
        mean = x.mean(dim=-1, keepdim=True)  # (batch, tokens, 1)
        centered = x - mean  # (batch, tokens, width)
        squares = centered * centered  # (batch, tokens, width)
        variance = squares.mean(dim=-1, keepdim=True)  # (batch, tokens, 1)
        steady = variance + 1e-5  # (batch, tokens, 1), never exactly 0
        spread = torch.sqrt(steady)  # (batch, tokens, 1)
        normal = centered / spread  # (batch, tokens, width)
        scaled = normal * self.scale  # (batch, tokens, width)
        return scaled + self.shift  # (batch, tokens, width)


class Attention(nn.Module):
    """Each token looks at itself and the tokens before it, and copies in a blend."""

    def __init__(self, config: Config) -> None:
        super().__init__()
        heads, width, head_width = config.heads, config.width, config.head_width
        # One small table per head, so the heads stay visibly separate.
        self.query_table = new_table(heads, width, head_width)
        self.query_bias = new_bias(heads, 1, head_width)
        self.key_table = new_table(heads, width, head_width)
        self.key_bias = new_bias(heads, 1, head_width)
        self.value_table = new_table(heads, width, head_width)
        self.value_bias = new_bias(heads, 1, head_width)
        # Puts the heads' answers back together into one row of `width` numbers.
        self.output_table = new_table(width, width)
        self.output_bias = new_bias(width)
        self.head_width = head_width

    def forward(
        self,
        x: Tensor,
        cache: BlockCache | None,
        trace: BlockTrace | None,
        head_mask: Tensor | None = None,
    ) -> tuple[Tensor, BlockCache]:
        """Return what to add to x, and the keys and values seen so far.

        `head_mask` (heads,) holds 1.0 for a head that is on and 0.0 for one that is
        off. A head that is off still gets its keys and values cached.
        """
        batch, tokens, width = x.shape  # x is (batch, tokens, width)
        # The extra 1 lets every head's table multiply the same rows.
        shared_rows = x.unsqueeze(1)  # (batch, 1, tokens, width)

        # What each token asks for, offers, and carries.
        query = shared_rows @ self.query_table  # (batch, heads, tokens, head_width)
        query = query + self.query_bias  # (batch, heads, tokens, head_width)
        key = shared_rows @ self.key_table  # (batch, heads, tokens, head_width)
        key = key + self.key_bias  # (batch, heads, tokens, head_width)
        value = shared_rows @ self.value_table  # (batch, heads, tokens, head_width)
        value = value + self.value_bias  # (batch, heads, tokens, head_width)

        if trace is not None:
            trace.query = query[0].detach()  # (heads, tokens, head_width)
            trace.key = key[0].detach()  # (heads, tokens, head_width)
            trace.value = value[0].detach()  # (heads, tokens, head_width)

        # Add the new keys and values to those of the earlier tokens.
        seen = 0
        if cache is not None:
            old_key, old_value = cache
            seen = old_key.shape[2]
            key = torch.cat([old_key, key], dim=2)  # (batch, heads, total, head_width)
            value = torch.cat([old_value, value], dim=2)  # same shape as key
        total = seen + tokens  # how many tokens the keys and values now cover

        # How well each query matches each key.
        matches = query @ key.transpose(-2, -1)  # (batch, heads, tokens, total)
        scores = matches / math.sqrt(self.head_width)  # (batch, heads, tokens, total)

        # No peeking: the token at place seen + i may look at places 0 up to seen + i.
        later = torch.ones(tokens, total, dtype=torch.bool)
        later = later.triu(diagonal=seen + 1)  # (tokens, total), True = later
        scores = scores.masked_fill(later, -math.inf)  # (batch, heads, tokens, total)

        attention = probabilities(scores)  # (batch, heads, tokens, total)
        if trace is not None:
            trace.attention = attention[0].detach()  # (heads, tokens, total)

        # Each token takes a blend of the values, weighted by attention.
        blend = attention @ value  # (batch, heads, tokens, head_width)
        if head_mask is not None:
            # A head that is off contributes nothing to the joined row.
            blend = blend * head_mask.view(1, -1, 1, 1)  # (batch, heads, tokens, hw)
        by_token = blend.transpose(1, 2)  # (batch, tokens, heads, head_width)
        joined = by_token.reshape(batch, tokens, width)  # (batch, tokens, width)
        output = joined @ self.output_table  # (batch, tokens, width)
        output = output + self.output_bias  # (batch, tokens, width)
        return output, (key, value)


class FeedForward(nn.Module):
    """Each token, on its own, matches itself against patterns and recalls an answer."""

    def __init__(self, config: Config) -> None:
        super().__init__()
        self.pattern_table = new_table(config.width, config.patterns)
        self.pattern_bias = new_bias(config.patterns)
        self.answer_table = new_table(config.patterns, config.width)
        self.answer_bias = new_bias(config.width)

    def forward(self, x: Tensor, trace: BlockTrace | None = None) -> Tensor:
        """Return what to add to x."""
        matches = x @ self.pattern_table  # (batch, tokens, patterns)
        matches = matches + self.pattern_bias  # (batch, tokens, patterns)
        # GELU is a smooth switch: a big match passes through, a negative one fades.
        # It is the one ready-made function here.
        strengths = functional.gelu(matches)  # (batch, tokens, patterns)
        if trace is not None:
            trace.pattern_strengths = strengths[0].detach()  # (tokens, patterns)
        answer = strengths @ self.answer_table  # (batch, tokens, width)
        return answer + self.answer_bias  # (batch, tokens, width)


class Block(nn.Module):
    """One attention step and one feed-forward step. Both add to x, never replace it."""

    def __init__(self, config: Config) -> None:
        super().__init__()
        self.attention_norm = Norm(config.width)
        self.attention = Attention(config)
        self.feed_forward_norm = Norm(config.width)
        self.feed_forward = FeedForward(config)

    def add_attention(
        self,
        x: Tensor,
        cache: BlockCache | None,
        trace: BlockTrace | None,
        head_mask: Tensor | None = None,
        on: bool = True,
    ) -> tuple[Tensor, BlockCache]:
        """x = x + attention(norm(x)), or just x when the block is off.

        An off block still works out attention, so the cache and the trace are
        complete, but adds none of it to x.
        """
        normed = self.attention_norm(x)  # (batch, tokens, width)
        found, new_cache = self.attention(normed, cache, trace, head_mask)
        # found is (batch, tokens, width)
        if not on:
            found = torch.zeros_like(found)  # (batch, tokens, width)
        if trace is not None:
            trace.attention_added = found[0].detach()  # (tokens, width)
        return x + found, new_cache  # (batch, tokens, width)

    def add_feed_forward(
        self, x: Tensor, trace: BlockTrace | None, on: bool = True
    ) -> Tensor:
        """x = x + feed_forward(norm(x)), or just x when the block is off."""
        normed = self.feed_forward_norm(x)  # (batch, tokens, width)
        recalled = self.feed_forward(normed, trace)  # (batch, tokens, width)
        if not on:
            recalled = torch.zeros_like(recalled)  # (batch, tokens, width)
        if trace is not None:
            trace.feed_forward = recalled[0].detach()  # (tokens, width)
        return x + recalled  # (batch, tokens, width)


class TinyGPT(nn.Module):
    """Token ids in, a score for every possible next word out."""

    def __init__(self, config: Config) -> None:
        super().__init__()
        self.config = config
        self.token_table = new_table(config.vocab_size, config.width)
        self.position_table = new_table(config.context, config.width)
        self.blocks = nn.ModuleList([Block(config) for _ in range(config.blocks)])
        self.final_norm = Norm(config.width)

    def readout(self, x: Tensor) -> Tensor:
        """Turn rows of numbers into a score per word.

        The token table is used again, flipped over: a row that looks like a word's
        row scores high for that word. GPT-2 shares its table the same way.

        x is (batch, tokens, width). A single row (width,) works too.
        """
        normed = self.final_norm(x)  # (batch, tokens, width)
        flipped = self.token_table.T  # (width, vocab)
        return normed @ flipped  # (batch, tokens, vocab)

    def guess(self, x: Tensor) -> Tensor:
        """Probabilities for the next word after the last token, for batch item 0."""
        last_row = x[0, -1]  # (width,)
        scores = self.readout(last_row)  # (vocab,)
        return probabilities(scores).detach()  # (vocab,)

    def guesses(self, x: Tensor) -> Tensor:
        """Probabilities for the next word after every token, for batch item 0."""
        scores = self.readout(x[0])  # (tokens, vocab)
        return probabilities(scores).detach()  # (tokens, vocab)

    def forward(
        self,
        ids: Tensor,
        cache: list[BlockCache] | None = None,
        trace: Trace | None = None,
        switches: Switches | None = None,
    ) -> tuple[Tensor, list[BlockCache]]:
        """Return scores (batch, tokens, vocab) and the new cache, one entry per block.

        With a cache, `ids` holds only the new tokens, and their positions carry on
        after the tokens already in the cache. `switches` turns heads or blocks off;
        None leaves everything on.
        """
        switches = switches or Switches()
        _, tokens = ids.shape  # ids is (batch, tokens)
        seen = 0
        if cache is not None:
            seen = cache[0][0].shape[2]
        if seen + tokens > self.config.context:
            raise ValueError(
                f"{seen + tokens} tokens do not fit in a context of "
                f"{self.config.context}"
            )

        positions = torch.arange(seen, seen + tokens)  # (tokens,)
        token_rows = self.token_table[ids]  # (batch, tokens, width)
        position_rows = self.position_table[positions]  # (tokens, width)
        x = token_rows + position_rows  # (batch, tokens, width)
        if trace is not None:
            trace.ids = ids[0].detach()  # (tokens,)
            trace.token_rows = token_rows[0].detach()  # (tokens, width)
            trace.position_rows = position_rows.detach()  # (tokens, width)
            trace.embedding = x[0].detach()  # (tokens, width)

        new_cache: list[BlockCache] = []
        for number, block in enumerate(self.blocks):
            # nn.ModuleList is untyped; this tells the type checker what is in it.
            assert isinstance(block, Block)
            block_cache = None if cache is None else cache[number]
            block_trace = None
            if trace is not None:
                block_trace = BlockTrace()
                trace.blocks.append(block_trace)

            head_mask = switches.head_mask(number, self.config.heads)  # (heads,)
            on = switches.block_on(number)

            x, block_cache = block.add_attention(
                x, block_cache, block_trace, head_mask, on
            )
            if block_trace is not None:
                block_trace.guess_after_attention = self.guess(x)  # (vocab,)
                block_trace.guesses_after_attention = self.guesses(x)  # (tokens, vocab)

            x = block.add_feed_forward(x, block_trace, on)
            if block_trace is not None:
                block_trace.guess_after_block = self.guess(x)  # (vocab,)
                block_trace.guesses_after_block = self.guesses(x)  # (tokens, vocab)

            new_cache.append(block_cache)

        scores = self.readout(x)  # (batch, tokens, vocab)
        if trace is not None:
            trace.scores = scores[0, -1].detach()  # (vocab,)
        return scores, new_cache
