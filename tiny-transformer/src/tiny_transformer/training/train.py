"""Train the tiny GPT on the sentences in `corpus`.

Training is a loop of three moves, repeated:
    guess      the model reads every sentence and scores each possible next word
    measure    the loss says how wrong those scores were (lower is better)
    nudge      every weight moves a little in the direction that lowers the loss

Shape names used in the comments:
    batch     the number of sentences (72). All of them go through every step.
    tokens    the length of the longest sentence. Shorter ones are padded.
    vocab     number of words the model knows
"""

from collections.abc import Callable

import torch
from torch import Tensor
from torch.nn import functional

from tiny_transformer.model.generate import END_ID
from tiny_transformer.model.gpt import Config, TinyGPT
from tiny_transformer.model.tokenizer import Tokenizer
from tiny_transformer.training.corpus import make_tokenizer, sentences

LEARNING_RATE = 3e-3
"""Roughly how far a weight moves per nudge. AdamW adjusts it for each weight."""

SKIP = -100
"""A target of -100 is ignored by cross_entropy. Padding gets this target."""


def make_batch(texts: list[str], tokenizer: Tokenizer) -> tuple[Tensor, Tensor]:
    """Turn sentences into inputs and targets, padded to the same length.

    For "the capital of peru is lima" the model is shown the sentence and must
    answer one word ahead at every place:
        inputs    the capital of peru is lima
        targets   capital of peru is lima END
    """
    sentences_as_ids = [tokenizer.encode(text) for text in texts]
    longest = max(len(ids) for ids in sentences_as_ids)

    inputs: list[list[int]] = []
    targets: list[list[int]] = []
    for ids in sentences_as_ids:
        padding = longest - len(ids)
        # Padding goes after the sentence. The model never looks ahead, so it cannot
        # change the scores of the real words, and its targets are skipped.
        inputs.append(ids + [END_ID] * padding)
        targets.append(ids[1:] + [END_ID] + [SKIP] * padding)
    return torch.tensor(inputs), torch.tensor(targets)  # both (batch, tokens)


def train(
    steps: int = 1500,
    seed: int = 0,
    report: Callable[[int, float], None] | None = None,
) -> tuple[TinyGPT, Tokenizer]:
    """Train a new model for `steps` steps. The same seed gives the same weights.

    `report(step, loss)` is called after every step, counting from 1.
    """
    torch.manual_seed(seed)  # the starting weights are random; the seed fixes them
    tokenizer = make_tokenizer()
    model = TinyGPT(Config(vocab_size=len(tokenizer.words)))
    inputs, targets = make_batch(sentences(), tokenizer)  # (batch, tokens)

    # AdamW starts from LEARNING_RATE and adjusts it for each weight, using what
    # it remembers of the recent steps.
    optimizer = torch.optim.AdamW(model.parameters(), lr=LEARNING_RATE)

    for step in range(1, steps + 1):
        # 1. Guess: a score for every word, at every place in every sentence.
        scores, _ = model(inputs)  # (batch, tokens, vocab)

        # 2. Measure how wrong: cross_entropy wants one row of scores per target.
        rows = scores.reshape(-1, scores.shape[-1])  # (batch * tokens, vocab)
        answers = targets.reshape(-1)  # (batch * tokens,)
        loss = functional.cross_entropy(rows, answers, ignore_index=SKIP)

        # 3. Nudge the weights: find which way each one should move, then move it.
        optimizer.zero_grad()  # forget the directions from the last step
        loss.backward()  # the direction for every weight, from the loss
        optimizer.step()  # move every weight a little

        if report is not None:
            report(step, loss.item())
    return model, tokenizer
