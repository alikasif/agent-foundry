import torch
from torch import Tensor

from tiny_transformer.model.generate import generate, pick_random, pick_top
from tiny_transformer.model.gpt import Config, TinyGPT, probabilities

VOCAB = 12
PROMPT = [3, 1, 4, 1, 5]


def make_model() -> TinyGPT:
    torch.manual_seed(0)
    model = TinyGPT(Config(vocab_size=VOCAB))
    # A fresh model has tiny weights, so every pick would look the same.
    for parameter in model.parameters():
        parameter.data = torch.randn_like(parameter) * 0.3
    return model


def always_one(probs: Tensor) -> int:
    """A pick that never returns 0, so generation does not stop early."""
    return 1


def test_probabilities_match_torch_softmax():
    scores = torch.randn(3, VOCAB)
    assert torch.allclose(probabilities(scores), torch.softmax(scores, dim=-1))


def test_pick_top_takes_the_biggest_probability():
    assert pick_top(torch.tensor([0.1, 0.6, 0.3])) == 1


def test_random_pick_repeats_with_same_seed():
    probs = probabilities(torch.randn(VOCAB))
    first = torch.Generator().manual_seed(7)
    second = torch.Generator().manual_seed(7)
    picks_one = [pick_random(probs, first) for _ in range(20)]
    picks_two = [pick_random(probs, second) for _ in range(20)]
    assert picks_one == picks_two


def test_cached_generation_matches_uncached():
    model = make_model()
    with_cache = generate(model, PROMPT, use_cache=True)
    without_cache = generate(model, PROMPT, use_cache=False)
    assert [t.token_id for t in with_cache] == [t.token_id for t in without_cache]
    for cached, uncached in zip(with_cache, without_cache):
        assert abs(cached.probability - uncached.probability) < 1e-5


def test_cache_grows():
    model = make_model()
    steps = generate(model, PROMPT, pick=always_one)
    for number, step in enumerate(steps):
        assert step.cached_tokens == 5 + number
        assert step.cache_bytes == 2560 + 512 * number


def test_no_cache_reports_zero():
    model = make_model()
    steps = generate(model, PROMPT, pick=always_one, use_cache=False)
    assert all(step.cached_tokens == 0 and step.cache_bytes == 0 for step in steps)


def test_stops_at_context():
    model = make_model()
    steps = generate(model, PROMPT, pick=always_one)
    assert len(steps) == 11


def test_stops_after_id_zero():
    model = make_model()
    steps = generate(model, PROMPT, pick=lambda probs: 0)
    assert [step.token_id for step in steps] == [0]
