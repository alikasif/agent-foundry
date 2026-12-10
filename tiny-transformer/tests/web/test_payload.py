import json

import torch

from tiny_transformer.model.gpt import TinyGPT
from tiny_transformer.model.tokenizer import Tokenizer
from tiny_transformer.web.payload import rounded, top_words


def test_rounded_gives_nested_lists_with_four_decimals():
    values = torch.tensor([[1 / 3, 2 / 3], [0.5, 1e-7]])
    assert rounded(values) == [[0.3333, 0.6667], [0.5, 0.0]]
    assert all(round(x, 4) == x for row in rounded(values) for x in row)
    json.dumps(rounded(values))


def test_top_words_highest_first(loaded: tuple[TinyGPT, Tokenizer]):
    _, tokenizer = loaded
    probs = torch.zeros(len(tokenizer.words))
    probs[3] = 0.6
    probs[1] = 0.3
    probs[2] = 0.1
    top = top_words(probs, tokenizer, count=2)
    assert top == [
        {"word": tokenizer.words[3], "probability": 0.6},
        {"word": tokenizer.words[1], "probability": 0.3},
    ]
