"""Save the trained model to one file, and load it back.

The file holds three things: the size of the model (its Config), the list of words,
and the weights. Nothing else is needed to rebuild the model.
"""

from dataclasses import asdict
from pathlib import Path

import torch

from tiny_transformer.model.gpt import Config, TinyGPT
from tiny_transformer.model.tokenizer import Tokenizer


def save_checkpoint(path: Path, model: TinyGPT, tokenizer: Tokenizer) -> None:
    """Write the config, the words and the weights to `path`."""
    path.parent.mkdir(parents=True, exist_ok=True)
    checkpoint = {
        "config": asdict(model.config),
        "words": tokenizer.words,
        "weights": model.state_dict(),
    }
    torch.save(checkpoint, path)


def load_checkpoint(path: Path) -> tuple[TinyGPT, Tokenizer]:
    """Rebuild the model and the tokenizer from a file made by `save_checkpoint`.

    `weights_only=True` means the file may hold only numbers, text and tensors, so
    loading it does not run code hidden in the file.
    """
    checkpoint = torch.load(path, weights_only=True)
    config = Config(**checkpoint["config"])
    model = TinyGPT(config)
    model.load_state_dict(checkpoint["weights"])
    tokenizer = Tokenizer(checkpoint["words"])
    return model, tokenizer
