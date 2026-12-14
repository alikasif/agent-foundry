import torch

from tiny_transformer.cli import DEFAULT_CHECKPOINT
from tiny_transformer.model.checkpoint import load_checkpoint
from tiny_transformer.model.switches import Switches
from tiny_transformer.model.trace import Trace

PROMPT = "the capital of poland is"


def run(switches: Switches | None = None):
    """Run the committed model on the prompt. Return trace, scores, cache, tokenizer."""
    model, tokenizer = load_checkpoint(DEFAULT_CHECKPOINT)
    model.eval()
    ids = torch.tensor([tokenizer.encode(PROMPT)])  # (1, 5)
    trace = Trace()
    with torch.no_grad():
        scores, cache = model(ids, trace=trace, switches=switches)
    return trace, scores, cache, tokenizer


def warsaw_probability(switches: Switches | None) -> float:
    trace, _, _, tokenizer = run(switches)
    warsaw = tokenizer.ids["warsaw"]
    return float(trace.blocks[-1].guess_after_block[warsaw])


def test_head_mask_marks_off_heads():
    switches = Switches(heads_off=frozenset({(1, 0)}))
    assert switches.head_mask(1, 2).tolist() == [0.0, 1.0]
    assert switches.head_mask(0, 2).tolist() == [1.0, 1.0]


def test_block_on_follows_blocks_off():
    switches = Switches(blocks_off=frozenset({1}))
    assert switches.block_on(0)
    assert not switches.block_on(1)


def test_all_on_matches_no_switches():
    _, plain_scores, plain_cache, _ = run(None)
    _, on_scores, on_cache, _ = run(Switches())
    assert torch.equal(plain_scores, on_scores)
    for plain, on in zip(plain_cache, on_cache):
        assert torch.equal(plain[0], on[0])
        assert torch.equal(plain[1], on[1])


def test_block_2_head_1_off_drops_warsaw():
    assert warsaw_probability(None) > 0.6
    assert warsaw_probability(Switches(heads_off=frozenset({(1, 0)}))) < 0.05


def test_skipped_block_adds_nothing():
    trace, _, _, _ = run(Switches(blocks_off=frozenset({1})))
    skipped = trace.blocks[1]
    assert torch.count_nonzero(skipped.attention_added) == 0
    assert torch.count_nonzero(skipped.feed_forward) == 0
    # Nothing changed the row, so the guess is the one after block 1.
    assert torch.allclose(
        skipped.guesses_after_block, trace.blocks[0].guesses_after_block
    )


def test_skipped_block_still_traces_attention_and_patterns():
    trace, _, _, _ = run(Switches(blocks_off=frozenset({1})))
    skipped = trace.blocks[1]
    assert skipped.attention.shape == (2, 5, 5)
    sums = skipped.attention.sum(dim=-1)
    assert torch.allclose(sums, torch.ones_like(sums), atol=1e-5)
    assert torch.count_nonzero(skipped.pattern_strengths) > 0


def test_skipped_block_keeps_cache_consistent():
    _, _, on_cache, _ = run(None)
    _, _, off_cache, _ = run(Switches(blocks_off=frozenset({1})))
    assert len(off_cache) == len(on_cache)
    for on, off in zip(on_cache, off_cache):
        assert off[0].shape == on[0].shape
        assert off[1].shape == on[1].shape
