import pytest

from tiny_transformer.cli import DEFAULT_CHECKPOINT
from tiny_transformer.model.checkpoint import load_checkpoint
from tiny_transformer.model.gpt import TinyGPT
from tiny_transformer.model.tokenizer import Tokenizer


@pytest.fixture(scope="module")
def loaded() -> tuple[TinyGPT, Tokenizer]:
    """The trained model and its tokenizer, loaded once per test module."""
    return load_checkpoint(DEFAULT_CHECKPOINT)
