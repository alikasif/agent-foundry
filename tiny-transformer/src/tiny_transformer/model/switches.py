"""Which parts of the model are turned off, for experiments.

Blocks and heads are counted from 0 here, so "block 2 head 1" is `(1, 0)`.
"""

from dataclasses import dataclass

import torch
from torch import Tensor


@dataclass(frozen=True)
class Switches:
    """Heads to silence and blocks to skip. The default leaves everything on."""

    heads_off: frozenset[tuple[int, int]] = frozenset()
    """Pairs of (block, head) whose blend is zeroed before the heads are joined."""
    blocks_off: frozenset[int] = frozenset()
    """Blocks that add nothing to the row, neither attention nor feed-forward."""

    def head_mask(self, block: int, heads: int) -> Tensor:
        """1.0 for each head that is on and 0.0 for each that is off, (heads,)."""
        on = [0.0 if (block, head) in self.heads_off else 1.0 for head in range(heads)]
        return torch.tensor(on)  # (heads,)

    def block_on(self, block: int) -> bool:
        """Whether this block adds anything to the row."""
        return block not in self.blocks_off
