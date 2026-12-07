from pathlib import Path

import torch

from tiny_transformer.model.checkpoint import load_checkpoint
from tiny_transformer.model.gpt import probabilities
from tiny_transformer.training.corpus import CAPITALS, make_tokenizer, sentences
from tiny_transformer.training.train import train

COMMITTED_WEIGHTS = Path(__file__).parents[2] / "checkpoints" / "tiny.pt"


def test_corpus_size():
    assert len(sentences()) == 72
    assert len(make_tokenizer().words) == 29  # 28 words, plus END


def test_training_lowers_loss():
    losses: list[float] = []
    train(steps=50, report=lambda step, loss: losses.append(loss))
    assert len(losses) == 50
    assert losses[-1] < losses[0]


def test_committed_weights_know_every_capital():
    model, tokenizer = load_checkpoint(COMMITTED_WEIGHTS)
    for country, capital in CAPITALS.items():
        ids = torch.tensor([tokenizer.encode(f"the capital of {country} is")])
        with torch.no_grad():
            scores, _ = model(ids)  # (batch, tokens, vocab)
        probs = probabilities(scores[0, -1])  # (vocab,)
        best = int(probs.argmax().item())
        capital_id = tokenizer.ids[capital]
        assert best == capital_id, country
        # The data says 3 of the 5 sentences that reach this point name the capital.
        assert 0.5 <= probs[capital_id].item() <= 0.7, country
