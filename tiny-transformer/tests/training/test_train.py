from pathlib import Path

import torch

from tiny_transformer.model.checkpoint import load_checkpoint
from tiny_transformer.model.generate import END_ID
from tiny_transformer.model.gpt import probabilities
from tiny_transformer.training.corpus import CAPITALS, make_tokenizer, sentences
from tiny_transformer.training.train import SKIP, make_batch, train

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


def test_make_batch_shifts_by_one_word_and_pads():
    tokenizer = make_tokenizer()
    short, long = "the capital is", "the capital of peru is lima"
    inputs, targets = make_batch([short, long], tokenizer)
    ids_short = tokenizer.encode(short)
    ids_long = tokenizer.encode(long)
    assert inputs.shape == targets.shape == (2, 6)
    # Each target is the next word; the last real word is followed by END.
    assert targets[1].tolist() == ids_long[1:] + [END_ID]
    # The short sentence is padded with END as input and SKIP as target.
    assert inputs[0].tolist() == ids_short + [END_ID] * 3
    assert targets[0].tolist() == ids_short[1:] + [END_ID] + [SKIP] * 3
    # The long sentence is not padded.
    assert inputs[1].tolist() == ids_long
