"""What the model records during one pass, so a walkthrough can show it.

The model only fills these in. It never prints. Everything is for batch item 0,
detached from the gradient machinery. Build a trace for a full pass, with no cache,
so that the shapes below hold.
"""

from dataclasses import dataclass, field

import torch
from torch import Tensor


def empty() -> Tensor:
    """A tensor with no numbers, the starting value of every field below."""
    return torch.zeros(0)


@dataclass
class BlockTrace:
    """What one block saw and did.

    `guess_after_*` are probabilities for the last token. `guesses_after_*` hold the
    same for every token, and their last row equals the matching `guess_after_*`.
    `attention_added` and `feed_forward` are what really reached each row, so they
    are zeros when the block is skipped.
    """

    query: Tensor = field(default_factory=empty)  # (heads, tokens, head_width)
    key: Tensor = field(default_factory=empty)  # (heads, tokens, head_width)
    value: Tensor = field(default_factory=empty)  # (heads, tokens, head_width)
    attention: Tensor = field(default_factory=empty)  # (heads, tokens, tokens)
    attention_added: Tensor = field(default_factory=empty)  # (tokens, width)
    pattern_strengths: Tensor = field(default_factory=empty)  # (tokens, patterns)
    feed_forward: Tensor = field(default_factory=empty)  # (tokens, width)
    guess_after_attention: Tensor = field(default_factory=empty)  # (vocab,)
    guess_after_block: Tensor = field(default_factory=empty)  # (vocab,)
    guesses_after_attention: Tensor = field(default_factory=empty)  # (tokens, vocab)
    guesses_after_block: Tensor = field(default_factory=empty)  # (tokens, vocab)


@dataclass
class Trace:
    """What the whole model saw and did. Pass an empty Trace() to forward."""

    ids: Tensor = field(default_factory=empty)  # (tokens,)
    token_rows: Tensor = field(default_factory=empty)  # (tokens, width)
    position_rows: Tensor = field(default_factory=empty)  # (tokens, width)
    embedding: Tensor = field(default_factory=empty)  # (tokens, width)
    """The word row plus the place row: what the first block receives."""
    blocks: list[BlockTrace] = field(default_factory=list)
    scores: Tensor = field(default_factory=empty)  # (vocab,) for the last token
