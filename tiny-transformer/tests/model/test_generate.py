import pytest
import torch
from torch import Tensor

from tiny_transformer.cli import DEFAULT_CHECKPOINT
from tiny_transformer.model.checkpoint import load_checkpoint
from tiny_transformer.model.generate import (
    generate,
    pick_random,
    pick_top,
    with_temperature,
)
from tiny_transformer.model.gpt import Config, TinyGPT, probabilities
from tiny_transformer.model.switches import Switches

VOCAB = 12
PROMPT = [3, 1, 4, 1, 5]


def make_model() -> TinyGPT:
    torch.manual_seed(0)
    model = TinyGPT(Config(vocab_size=VOCAB))
    return model


def always_one(probs: Tensor) -> int:
    """A pick that never returns 0, so generation does not stop early."""
    return 1


def test_probabilities_match_torch_softmax():
    torch.manual_seed(0)
    scores = torch.randn(3, VOCAB)
    assert torch.allclose(probabilities(scores), torch.softmax(scores, dim=-1))


def test_pick_top_takes_the_biggest_probability():
    assert pick_top(torch.tensor([0.1, 0.6, 0.3])) == 1


def test_random_pick_repeats_with_same_seed():
    torch.manual_seed(0)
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
    cached_ids = [t.token_id for t in with_cache]
    assert cached_ids == [t.token_id for t in without_cache]
    assert len(set(cached_ids)) > 1  # the ids vary, so the match means something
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


def test_temperature_one_equals_probabilities():
    torch.manual_seed(0)
    scores = torch.randn(VOCAB)
    assert torch.allclose(with_temperature(scores, 1.0), probabilities(scores))


def test_lower_temperature_sharpens():
    torch.manual_seed(0)
    scores = torch.randn(VOCAB)
    top = int(scores.argmax().item())
    cold = with_temperature(scores, 0.5)[top]
    normal = with_temperature(scores, 1.0)[top]
    hot = with_temperature(scores, 2.0)[top]
    assert cold > normal > hot


@pytest.mark.parametrize("tiny", [1e-40, 1e-45, 1e-60])
def test_tiny_temperature_is_finite_and_picks_the_top(tiny):
    torch.manual_seed(0)
    scores = torch.randn(VOCAB)
    probs = with_temperature(scores, tiny)
    assert torch.isfinite(probs).all()
    assert abs(float(probs.sum().item()) - 1.0) < 1e-6
    assert int(probs.argmax().item()) == int(scores.argmax().item())
    pick_random(probs, torch.Generator().manual_seed(0))  # does not raise


@pytest.mark.parametrize("bad", [0, -1, float("nan"), float("inf")])
def test_temperature_must_be_positive(bad):
    with pytest.raises(ValueError, match="temperature must be above 0"):
        with_temperature(torch.zeros(VOCAB), bad)


def test_generate_defaults_unchanged():
    model, tokenizer = load_checkpoint(DEFAULT_CHECKPOINT)
    steps = generate(model, tokenizer.encode("the capital of poland is"))
    assert [step.token_id for step in steps] == [28, 0]
    assert abs(steps[0].probability - 0.6577784) < 1e-5
    assert abs(steps[1].probability - 0.9997866) < 1e-5


def test_generate_random_same_seed_same_words():
    model = make_model()

    def run() -> list[int]:
        dice = torch.Generator().manual_seed(7)
        steps = generate(model, PROMPT, pick=lambda probs: pick_random(probs, dice))
        return [step.token_id for step in steps]

    assert run() == run()


def test_generate_max_words_caps_answer():
    model = make_model()
    steps = generate(model, PROMPT, pick=always_one, max_words=1)
    assert len(steps) == 1


def test_generate_passes_switches():
    model, tokenizer = load_checkpoint(DEFAULT_CHECKPOINT)
    ids = tokenizer.encode("the capital of poland is")
    warsaw = tokenizer.ids["warsaw"]
    off = Switches(heads_off=frozenset({(1, 0)}))
    assert generate(model, ids)[0].token_id == warsaw
    assert generate(model, ids, switches=off)[0].token_id != warsaw


def test_generate_passes_switches_on_cached_passes():
    model = make_model()
    off = Switches(blocks_off=frozenset({0}))
    steps = generate(model, PROMPT, pick=always_one, switches=off)
    plain = generate(model, PROMPT, pick=always_one)
    assert any(a.probability != b.probability for a, b in zip(steps, plain))
    uncached = generate(model, PROMPT, pick=always_one, switches=off, use_cache=False)
    for cached, whole in zip(steps, uncached):
        assert abs(cached.probability - whole.probability) < 1e-5


def test_generated_token_probs_sum_to_one():
    model = make_model()
    for step in generate(model, PROMPT, pick=always_one):
        assert step.probs.shape == (VOCAB,)
        assert abs(float(step.probs.sum().item()) - 1.0) < 1e-5
        assert float(step.probs[step.token_id].item()) == step.probability
