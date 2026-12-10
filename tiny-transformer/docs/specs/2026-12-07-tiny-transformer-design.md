# Tiny transformer: design

Status: approved 2026-12-07.

## Intent

A very small GPT, really trained on toy sentences, that shows every step from text
in to next token out. Based on
[What is a Transformer?](https://theaiengineer.substack.com/p/what-is-a-transformer).

Two uses, both from the owner:

- Read the code line by line.
- Walk a colleague through how GPT works.

## Scope

- **Goal:** each demo step maps to one short, named piece of code.
- **Goal:** same numbers on every run of the demo.
- **Not now:** interactive page. It comes after the owner verifies this version and
  gets its own design.
- **Failure would be:** hand-set or faked weights; clever code that is hard to read.

## Approaches

| Way | Trade-off |
|---|---|
| **1. PyTorch basics + terminal walkthrough (picked by owner)** | Least code to read. Plain visuals, large torch download. |
| 2. Pure NumPy + terminal walkthrough | Nothing hidden, but much extra gradient code that the article does not cover. |
| 3. Option 1's model + browser page | Best looking, but mostly UI code. Becomes the next phase. |

## Layout

```
tiny-transformer/
  pyproject.toml
  README.md                 how to run, reading order, demo script
  checkpoints/tiny.pt       trained weights, committed
  src/tiny_transformer/
    cli.py                  train | demo, no logic
    model/
      tokenizer.py          words <-> ids
      gpt.py                embeddings, attention, feed-forward, blocks, scores
      trace.py              data recorded during one pass
      generate.py           pick a token, loop, KV cache
    training/
      corpus.py             toy sentences
      train.py              training loop
    walkthrough/
      steps.py              the 8 steps, rendered from a trace
  tests/                    mirrors src
```

Dependencies: `model` imports nothing internal. `training` and `walkthrough` import
`model` only. `cli.py` may import everything.

## Design

Everything here is the builder's call unless marked otherwise.

**Model.** GPT-2 layout, shrunk:

| | Tiny | GPT-2 small |
|---|---|---|
| Vocabulary | about 35 words | 50,257 |
| Numbers per token | 32 | 768 |
| Blocks | 2 | 12 |
| Heads per block | 2 | 12 |
| Feed-forward patterns | 128 | 3,072 |
| Context window | 16 | 1,024 |

- Weights are plain `nn.Parameter` tables and the math is explicit `@`. No
  `nn.Linear`, `nn.LayerNorm` or `nn.Transformer`. PyTorch supplies gradients and the
  optimizer.
- Shapes are commented on each line.

**Corpus.** About 8 countries and their capitals.

- Several sentence shapes, so the country is not always in the same position and the
  model has to use attention to find it.
- "the capital of X is" mostly ends in the capital and sometimes in a filler word
  ("old", "big"). So the model is honestly unsure, and sampling gives different
  answers to the same question, as in the article.

**Trace.** The forward pass records tokens, embeddings, query/key/value, attention
weights per head, feed-forward output, a readout per block, and final scores. It never
prints. The walkthrough only renders the trace, so the later page can render the same
data without changes to the model.

**Walkthrough.** `uv run tiny demo "the capital of poland is"`. Enter moves on;
`--no-pause` runs straight through. Each step names the function it shows.

1. Tokens: words to ids.
2. Embeddings: token row + position row.
3. Query, key, value: one head, for the last token.
4. Attention: who the last token looks at, per head and block.
5. Feed-forward: how it changes the leading guess.
6. Guess after each block, labelled "what the model would say if it stopped here".
   This is a logit-lens readout, not a real output.
7. Scores to probabilities, then pick: top choice vs five seeded random picks.
8. Repeat: generate to the end, with the KV cache size after each token.

An unknown word, or a prompt that does not fit the context window, gives a clear
message. For an unknown word it also lists the vocabulary.

**Repeatable.** Fixed seed, and the demo loads committed weights instead of training.
`uv run tiny train` rebuilds them on CPU.

## Known risk

A model this small may not split the work as neatly as GPT-2 does (attention fetches
"poland", feed-forward recalls "warsaw"). The demo shows what it actually learned, and
the README says so.

## Tests

- Tokenizer round trip; unknown word error.
- Attention rows sum to 1; no token looks at later tokens.
- Generation with the KV cache matches generation without it.
- Committed weights rank the right capital first for every country.
- `demo --no-pause` runs all 8 steps.

## Constraints

Python 3.13, uv only, ruff, pyrefly, CPU on Windows.
