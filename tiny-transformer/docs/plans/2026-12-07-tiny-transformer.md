# Tiny Transformer Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A really trained, very small GPT whose every step can be read in code and shown in the terminal.

**Architecture:** `model/` holds the math and records each pass into a `Trace`; it never prints. `training/` makes the weights. `walkthrough/` turns a `Trace` into 8 terminal steps.

**Tech Stack:** Python 3.13, uv, PyTorch (CPU), pytest, ruff, pyrefly.

**Spec:** `tiny-transformer/docs/specs/2026-12-07-tiny-transformer-design.md`

## Global Constraints

- All paths below are relative to `agent-foundry/tiny-transformer/`. Branch: `feat/tiny-transformer`. Stage files by explicit path; other untracked files in the repo are not ours.
- uv only, never pip. Package `tiny_transformer`, command `tiny`, src layout, hatchling. Copy the tool config style of `../mcp-code-exec/pyproject.toml`.
- Look up torch APIs with ctx7 (`/websites/pytorch`) before using them.
- `nn.Parameter` tables and explicit `@` only. No `nn.Linear`, `nn.LayerNorm`, `nn.Embedding`, `nn.Transformer*`, `scaled_dot_product_attention`.
- `model` imports nothing internal outside `model`. `training` and `walkthrough` import `model` only. `cli.py` may import all and only parses arguments and wires calls.
- The code is teaching material: one operation per line, tensor shape in a comment on each line of math, plain names, no cleverness.
- Before each commit: `uv run ruff format .`, `uv run ruff check .`, `uv run pyrefly check`, `uv run pytest`, all clean.
- Never hand-set weights, and never alter output to look like the article.

## Review Focus

1. Piped or legacy Windows console (cp1252): bars still print, no `UnicodeEncodeError`. (Task 4)
2. Prompt typed naturally, "The capital of Poland is": works like lower case. (Task 1)
3. Empty or too-long prompt: one-line message, exit code 2, no traceback. (Tasks 1, 4)
4. One-word prompt, and a prompt that is already a full sentence: all 8 steps run. (Task 4)
5. Ctrl+C or end of input at a pause: quits quietly. (Task 4)

## Files

```
src/tiny_transformer/
  cli.py
  model/        tokenizer.py  gpt.py  trace.py  generate.py  checkpoint.py
  training/     corpus.py  train.py
  walkthrough/  steps.py
tests/          mirrors src
checkpoints/tiny.pt
```

`checkpoint.py` is an addition to the spec's tree: both training and the demo need it.

---

### Task 1: Tokenizer and model

**Files:** create `pyproject.toml`, `uv.lock`, package `__init__.py` files, `model/tokenizer.py`, `model/trace.py`, `model/gpt.py`, `tests/model/test_tokenizer.py`, `tests/model/test_gpt.py`

**Produces:**
- `END = "<end>"`, always id 0. `class PromptError(ValueError)`
- `Tokenizer(words: list[str])`: `.words` is `[END]` + sorted unique words. `.encode(text: str, limit: int | None = None) -> list[int]`, `.decode(ids: list[int]) -> str`
- `Config(vocab_size, width=32, blocks=2, heads=2, patterns=128, context=16)`, frozen dataclass
- `BlockCache = tuple[Tensor, Tensor]`: keys and values, each `(batch, heads, seen, head_width)`
- `TinyGPT(config)`: `.forward(ids: Tensor, cache: list[BlockCache] | None = None, trace: Trace | None = None) -> tuple[Tensor, list[BlockCache]]`; scores are `(batch, tokens, vocab)`. `.readout(x: Tensor) -> Tensor` is final norm, then `@` the token table transposed (shared table, as in GPT-2)
- `Trace`: `ids`, `token_rows`, `position_rows`, `blocks: list[BlockTrace]`, `scores` (last token)
- `BlockTrace`: `query`, `key`, `value` `(heads, tokens, head_width)`; `attention` `(heads, tokens, tokens)`; `feed_forward` `(tokens, width)`; `guess_after_attention` and `guess_after_block`, probabilities `(vocab,)` for the last token via `readout`

- [ ] **Step 1:** Scaffold the project; `uv add torch`; `uv add --dev pytest ruff pyrefly`.
- [ ] **Step 2:** Write failing tests.
  - `test_round_trip`: `decode(encode("the capital of poland is")) == "the capital of poland is"`
  - `test_upper_case_is_accepted`: `encode("The Poland") == encode("the poland")`
  - `test_unknown_word_lists_vocabulary`: `PromptError` whose message contains `germany` and `poland`
  - `test_empty_prompt`: `encode("  ")` raises `PromptError`
  - `test_too_long_prompt`: 16 words with `limit=15` raises `PromptError` containing `15`; 15 words pass
  - `test_attention_rows_sum_to_one`: every row of every head, `atol=1e-5`
  - `test_no_peeking`: attention above the diagonal is exactly 0, and changing the last id leaves scores at earlier positions unchanged
  - `test_cache_matches_full_pass`: feeding 5 ids one at a time with the cache gives the full pass's last scores, `atol=1e-5`
  - `test_trace_does_not_change_scores`
- [ ] **Step 3:** Run `uv run pytest`; expect import failures.
- [ ] **Step 4:** Implement. GPT-2 order: `x = x + attention(norm(x))`, then `x = x + feed_forward(norm(x))`, GELU, learned positions. With a cache, positions start at `seen`. Initial weights: normal, std 0.02; biases 0; norm scale 1. Trace records batch item 0, detached.
- [ ] **Step 5:** Run all checks; expect pass. Commit `feat(tiny-transformer): tokenizer and model`.

### Task 2: Picking and generation

**Files:** create `model/generate.py`, `tests/model/test_generate.py`

**Consumes:** `TinyGPT`, `BlockCache` from Task 1.

**Produces:**
- `probabilities(scores: Tensor) -> Tensor`, softmax written out with exp and sum, after subtracting the max
- `pick_top(probs: Tensor) -> int`; `pick_random(probs: Tensor, generator: torch.Generator) -> int`
- `GeneratedToken(token_id: int, probability: float, cached_tokens: int, cache_bytes: int)`, frozen dataclass
- `generate(model: TinyGPT, ids: list[int], pick: Callable[[Tensor], int] = pick_top, use_cache: bool = True) -> list[GeneratedToken]`: stops after id 0, or when prompt + answer reaches `context`. Without the cache, both cache fields are 0.

- [ ] **Step 1:** Write failing tests, on an untrained model with a fixed seed.
  - `test_probabilities_match_torch_softmax`
  - `test_random_pick_repeats_with_same_seed`
  - `test_cached_generation_matches_uncached`: same token ids
  - `test_cache_grows`: a 5-token prompt gives `cached_tokens == 5` and `cache_bytes == 2560` first, then 512 bytes more per token. Use a `pick` that always returns 1 so it does not stop early
  - `test_stops_at_context`: same `pick`, 5-token prompt, gives 11 tokens
- [ ] **Step 2:** Run; expect failure. Implement. Run all checks; expect pass.
- [ ] **Step 3:** Commit `feat(tiny-transformer): generation with KV cache`.

### Task 3: Training and saved weights

**Files:** create `training/corpus.py`, `training/train.py`, `model/checkpoint.py`, `cli.py`, `checkpoints/tiny.pt`, `tests/training/test_train.py`, `tests/model/test_checkpoint.py`

**Produces:**
- `CAPITALS: dict[str, str]`: poland warsaw, france paris, italy rome, spain madrid, japan tokyo, egypt cairo, india delhi, peru lima
- `sentences() -> list[str]`, 72 in total. Per country X with capital C: `the capital of X is C` three times; once each `the capital of X is old`, `the capital of X is big`, `C is the capital of X`, `in X the capital is C`, `X has a capital called C`, `people in X visit C`
- `train(steps: int = 1500, seed: int = 0, report: Callable[[int, float], None] | None = None) -> tuple[TinyGPT, Tokenizer]`
- `save_checkpoint(path: Path, model: TinyGPT, tokenizer: Tokenizer) -> None`; `load_checkpoint(path: Path) -> tuple[TinyGPT, Tokenizer]`. Stores config, words and weights; loads with `weights_only=True`
- `tiny train [--checkpoint PATH]`, default `<project>/checkpoints/tiny.pt`; prints the loss every 100 steps

- [ ] **Step 1:** Write failing tests.
  - `test_corpus_size`: 72 sentences, 29 vocabulary entries including `END`
  - `test_training_lowers_loss`: 50 steps; last reported loss below the first
  - `test_checkpoint_round_trip`: same scores after save and load
  - `test_committed_weights_know_every_capital`: for each country, `the capital of X is` ranks C first with probability 0.5 to 0.7 (the data says 0.6)
- [ ] **Step 2:** Implement. Every step uses all sentences as one batch: inputs are the sentence, targets are the next word and then `END`; padded targets are -100 in `cross_entropy`. AdamW, learning rate 3e-3.
- [ ] **Step 3:** Run `uv run tiny train`, then all checks; expect pass. If the capitals test fails, tune only steps and learning rate, and report the change.
- [ ] **Step 4:** Commit with the weights: `feat(tiny-transformer): training and weights`.

### Task 4: Walkthrough, demo command, README

**Files:** create `walkthrough/steps.py`, `README.md`, `tests/walkthrough/test_steps.py`, `tests/test_cli.py`; modify `cli.py`

**Consumes:** everything above.

**Produces:**
- `Demo(model, tokenizer, ids, trace, seed)`; `make_demo(model: TinyGPT, tokenizer: Tokenizer, prompt: str, seed: int = 0) -> Demo`, encoding with `limit=context - 1`
- `Step(title: str, code: str, render: Callable[[Demo], str])`; `STEPS: list[Step]`, the spec's 8 in order. `code` looks like `model/gpt.py: Attention.forward`
- `run(demo: Demo, pause: Callable[[], None], show: Callable[[str], None] = print) -> None`. Header line: `STEP 4/8  ATTENTION    model/gpt.py: Attention.forward`
- `tiny demo [PROMPT] [--no-pause] [--seed N] [--checkpoint PATH]`, default prompt `the capital of poland is`

Rendering: lines at most 88 characters. Vectors show the first 6 numbers, then `... (32 numbers)`. Guesses show the top 5 with bars. Each step opens with one plain sentence on what it does. Step 5 shows the top guesses before and after feed-forward, per block. Step 6 includes "what the model would say if it stopped here". Step 7 shows the top choice, then five seeded random picks.

- [ ] **Step 1:** Write failing tests.
  - `test_all_steps_render`, for `the capital of poland is`, `the`, and `warsaw is the capital of poland`: 8 headers, no line over 88
  - `test_code_references_exist`: the file in each `Step.code` exists and contains the last part of the name
  - `test_random_picks_repeat_with_same_seed`
  - `test_demo_prints_on_legacy_console`: subprocess with `PYTHONIOENCODING=cp1252` and `demo --no-pause`; exit 0, UTF-8 output contains `STEP 8/8` and `█`
  - `test_bad_prompt_is_one_line`: `germany`, an empty prompt and 16 words each exit 2 with no `Traceback` in stderr
  - `test_missing_checkpoint`: exit 2, message contains `tiny train`
  - `test_end_of_input_quits_quietly` and `test_ctrl_c_quits_quietly`: `input` raising `EOFError` or `KeyboardInterrupt`; exit 0, no traceback
- [ ] **Step 2:** Implement; `cli.main` switches stdout to UTF-8 first. Run all checks; expect pass.
- [ ] **Step 3:** Write `README.md`: quick start, reading order (`tokenizer.py`, `gpt.py`, `generate.py`, `train.py`), one talking point per demo step, size table against GPT-2 small, how to retrain, and what the trained model really does in attention and feed-forward, copied from actual demo output.
- [ ] **Step 4:** Run `uv run tiny demo --no-pause`, read it as a newcomer, fix anything unclear. Commit `feat(tiny-transformer): terminal walkthrough`.
