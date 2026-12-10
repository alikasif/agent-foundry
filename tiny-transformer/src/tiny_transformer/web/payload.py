"""Turn tensors and words into plain lists and dicts that JSON can carry."""

from torch import Tensor

from tiny_transformer.model.tokenizer import Tokenizer

DECIMALS = 4
"""Every number sent to the page is rounded to this many decimals."""


def rounded(t: Tensor) -> list:
    """The tensor as nested lists, each number rounded to 4 decimals."""
    # double first: a float32 such as 0.3333 prints as 0.33329999446868896
    return t.detach().double().round(decimals=DECIMALS).tolist()


def top_words(probs: Tensor, tokenizer: Tokenizer, count: int = 5) -> list[dict]:
    """The `count` likeliest words from (vocab,) probabilities, highest first."""
    best = probs.topk(min(count, probs.shape[0]))  # values and places, (count,)
    return [
        {
            "word": tokenizer.words[place],
            "probability": round(float(value), DECIMALS),
        }
        for value, place in zip(best.values.tolist(), best.indices.tolist())
    ]
