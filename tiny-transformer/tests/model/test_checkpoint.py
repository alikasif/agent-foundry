from pathlib import Path

import torch

from tiny_transformer.model.checkpoint import load_checkpoint, save_checkpoint
from tiny_transformer.model.gpt import Config, TinyGPT
from tiny_transformer.model.tokenizer import Tokenizer

WORDS = ["the", "capital", "of", "france", "is", "paris"]


def test_checkpoint_round_trip(tmp_path: Path):
    torch.manual_seed(0)
    tokenizer = Tokenizer(WORDS)
    model = TinyGPT(Config(vocab_size=len(tokenizer.words)))
    path = tmp_path / "tiny.pt"

    save_checkpoint(path, model, tokenizer)
    loaded_model, loaded_tokenizer = load_checkpoint(path)

    assert loaded_tokenizer.words == tokenizer.words
    assert loaded_model.config == model.config
    ids = torch.tensor([tokenizer.encode("the capital of france is")])
    with torch.no_grad():
        scores, _ = model(ids)
        loaded_scores, _ = loaded_model(ids)
    assert torch.equal(scores, loaded_scores)
