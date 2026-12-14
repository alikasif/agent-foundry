import torch
from torch import Tensor

from tiny_transformer.model.gpt import Config, TinyGPT, probabilities
from tiny_transformer.model.trace import Trace

VOCAB = 12


def make_model() -> TinyGPT:
    torch.manual_seed(0)
    model = TinyGPT(Config(vocab_size=VOCAB))
    # A fresh model has tiny weights, so every attention row is almost flat.
    # Random weights make the tests below sharper.
    for parameter in model.parameters():
        parameter.data = torch.randn_like(parameter) * 0.3
    return model


def make_ids() -> Tensor:
    return torch.tensor([[3, 1, 4, 1, 5, 9]])  # (batch=1, tokens=6)


def test_probabilities_sum_to_one_and_keep_minus_infinity_at_zero():
    scores = torch.tensor([[1.0, 2.0, float("-inf")], [0.0, 0.0, 0.0]])
    result = probabilities(scores)
    assert torch.allclose(result.sum(dim=-1), torch.ones(2))
    assert result[0, 2] == 0.0


def test_attention_rows_sum_to_one():
    model = make_model()
    trace = Trace()
    model(make_ids(), trace=trace)
    for block in trace.blocks:
        sums = block.attention.sum(dim=-1)  # (heads, tokens)
        assert torch.allclose(sums, torch.ones_like(sums), atol=1e-5)


def test_no_peeking():
    model = make_model()
    ids = make_ids()
    trace = Trace()
    scores, _ = model(ids, trace=trace)
    for block in trace.blocks:
        above_diagonal = block.attention.triu(diagonal=1)  # (heads, tokens, tokens)
        assert torch.all(above_diagonal == 0.0)
    changed = ids.clone()
    changed[0, -1] = 7
    changed_scores, _ = model(changed)
    assert torch.allclose(scores[:, :-1], changed_scores[:, :-1], atol=1e-6)
    assert not torch.allclose(scores[:, -1], changed_scores[:, -1], atol=1e-6)


def test_cache_matches_full_pass():
    model = make_model()
    ids = make_ids()[:, :5]
    full_scores, _ = model(ids)
    cache = None
    for position in range(5):
        one_id = ids[:, position : position + 1]  # (batch, 1)
        last_scores, cache = model(one_id, cache=cache)
    assert torch.allclose(last_scores[:, -1], full_scores[:, -1], atol=1e-5)


def test_cache_holds_keys_and_values_for_every_token_seen():
    model = make_model()
    _, cache = model(make_ids())
    assert len(cache) == 2
    keys, values = cache[0]
    assert keys.shape == (1, 2, 6, 16)
    assert values.shape == (1, 2, 6, 16)


def test_trace_does_not_change_scores():
    model = make_model()
    ids = make_ids()
    plain_scores, _ = model(ids)
    traced_scores, _ = model(ids, trace=Trace())
    assert torch.equal(plain_scores, traced_scores)


def test_trace_records_the_last_token_guesses():
    model = make_model()
    trace = Trace()
    scores, _ = model(make_ids(), trace=trace)
    assert trace.ids.tolist() == [3, 1, 4, 1, 5, 9]
    assert trace.token_rows.shape == (6, 32)
    assert trace.position_rows.shape == (6, 32)
    # The embedding is what the first block receives: word row plus place row.
    assert trace.embedding.shape == (6, 32)
    assert torch.equal(trace.embedding, trace.token_rows + trace.position_rows)
    assert len(trace.blocks) == 2
    block = trace.blocks[0]
    assert block.query.shape == (2, 6, 16)
    assert block.attention.shape == (2, 6, 6)
    assert block.feed_forward.shape == (6, 32)
    assert block.guess_after_attention.shape == (VOCAB,)
    assert torch.allclose(block.guess_after_block.sum(), torch.tensor(1.0))
    assert torch.allclose(trace.scores, scores[0, -1])
    last_guess = probabilities(trace.scores)
    assert torch.allclose(trace.blocks[-1].guess_after_block, last_guess, atol=1e-6)


def test_trace_new_field_shapes():
    model = make_model()
    trace = Trace()
    model(make_ids()[:, :5], trace=trace)  # 5 tokens
    for block in trace.blocks:
        assert block.attention_added.shape == (5, 32)
        assert block.pattern_strengths.shape == (5, 128)
        assert block.guesses_after_attention.shape == (5, VOCAB)
        assert block.guesses_after_block.shape == (5, VOCAB)
        for guesses in (block.guesses_after_attention, block.guesses_after_block):
            assert torch.allclose(guesses.sum(dim=-1), torch.ones(5), atol=1e-5)


def test_last_row_of_guesses_equals_last_token_guess():
    model = make_model()
    trace = Trace()
    model(make_ids(), trace=trace)
    for block in trace.blocks:
        assert torch.allclose(block.guesses_after_block[-1], block.guess_after_block)
        assert torch.allclose(
            block.guesses_after_attention[-1], block.guess_after_attention
        )
