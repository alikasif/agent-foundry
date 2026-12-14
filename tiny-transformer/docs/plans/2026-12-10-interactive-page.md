# Interactive Page Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `uv run tiny serve` opens a local page where an engineer explores the real tiny GPT alone: a diagram of the model, a detail panel per step, a guided tour, generation, temperature/seed, and switching heads and blocks off.

**Architecture:** The model gains optional `Switches`, a temperature, and three more Trace fields; default behaviour is unchanged. A new `web` package runs prompts (`runs.py`), turns results into JSON-ready dicts (`payload.py`), holds the tour (`tour.py`) and serves routes plus static files (`app.py`). The page is plain HTML/CSS/JS with no build step.

**Tech Stack:** Python 3.13, uv, PyTorch, FastAPI, uvicorn, pydantic (via FastAPI), httpx (dev, for TestClient), plain JavaScript.

**Spec:** `tiny-transformer/docs/specs/2026-12-10-interactive-page-design.md`

All paths below are relative to `tiny-transformer/`. Run commands from there.

## Global Constraints

- `uv` only; Python 3.13. Add deps with `uv add fastapi uvicorn` and `uv add --dev httpx`.
- The model's maths does not change. With default arguments (no switches, temperature 1.0), every existing output and test stays identical.
- The terminal demo keeps working with unchanged output; all existing tests stay green.
- Server binds `127.0.0.1` only. Default port 8000; if taken, use a free port.
- Page: plain HTML, CSS, JS files in `src/tiny_transformer/web/static/`. No framework, no build step, no CDN, works offline.
- Blocks and heads are numbered from 1 in the page, the captions and the API. Internally (model, `Switches`) they are 0-based. "block 2 head 1" = index (1, 0).
- Prompt limit: `context - 1` = 15 words (the tokenizer's existing `limit`). 7+ words gets the warning: position rows 6–15 are untrained, so answers are guesswork.
- Numbers in API responses are rounded to 4 decimals.
- Every number on the page comes from the real model. A switched-off part's "what it added" and every guess show what really reached the row (zeros for the off part); its attention pattern is still shown, labelled "off: not added".
- Captions must be true for any prompt. Poland-specific notes are separate, marked "about the Poland prompt", and shown only when the prompt is exactly "the capital of poland is" and the switches match the note's `requires`.
- Lint and types: `uv run ruff check`, `uv run ruff format --check`, `uv run pyrefly check` clean.
- Code style matches the existing package: plain names, short docstrings, shape comments on tensor lines.

## Rulings (made while planning)

- Spec says the guess fields "become (tokens, vocab)". Instead the Trace **adds** `guesses_after_attention` and `guesses_after_block` (tokens, vocab) and keeps the existing last-token fields. Why: the terminal demo stays untouched (open for extension, closed for change). Task 1 updates the spec line.
- A switched-off head: its blend is zeroed before the heads are joined; the attention output bias is still added (standard head ablation). A skipped block computes attention and feed-forward but adds neither; the cache still gets its keys and values.

## Structure

```
src/tiny_transformer/
├── cli.py                 # + `serve` subcommand, no logic
├── model/
│   ├── switches.py        # NEW: Switches
│   ├── gpt.py             # forward(..., switches=None); new trace fields
│   ├── trace.py           # 3 new fields
│   ├── generate.py        # temperature, switches; GeneratedToken.probs
│   ├── tokenizer.py       # PromptError.unknown
│   └── checkpoint.py
├── training/              # unchanged
├── walkthrough/           # unchanged
└── web/                   # NEW
    ├── __init__.py
    ├── runs.py            # requests -> model runs (no HTTP)
    ├── payload.py         # tensors -> rounded JSON-ready dicts
    ├── tour.py            # the 8 tour steps
    ├── app.py             # FastAPI routes + static mount
    └── static/            # index.html, app.js, style.css
tests/ mirrors src; tests/web/ is new.
```

Dependency direction: `cli` → `web`, `walkthrough`, `training` → `model`. `web` never imports `walkthrough` or `training`. Inside `web`: `app` → `runs`, `tour`; `runs` → `payload` → `model`.

## Review Focus

1. Switches out of range (block 3, head 0, negative) → 400 with a message naming the valid range, not a 500. Test in Task 4.
2. Temperature ≤ 0 or not a number → 400, not a crash or NaN probabilities. Test in Task 4 (API) and Task 2 (model `ValueError`).
3. Generate when the prompt already has 15 words → one step at most, then stop; `words` larger than the room left is capped, not an error. Test in Task 3.
4. Prompt with extra spaces or capitals ("  The Capital of POLAND is ") works the same as the clean prompt (tokenizer lowercases and splits). Test in Task 3.
5. Both blocks skipped → the page still renders (guesses come from the embedding alone), no division by zero or empty arrays. Test in Task 3.

---

### Task 1: Switches and new Trace fields

**Files:**
- Create: `src/tiny_transformer/model/switches.py`
- Modify: `src/tiny_transformer/model/gpt.py`, `src/tiny_transformer/model/trace.py`
- Modify: `docs/specs/2026-12-10-interactive-page-design.md` (the "become (tokens, vocab)" line → "are added as new fields")
- Test: `tests/model/test_switches.py`, `tests/model/test_gpt.py`

**Interfaces:**
- Produces:
  - `Switches` (frozen dataclass): `heads_off: frozenset[tuple[int, int]] = frozenset()` (0-based block, head), `blocks_off: frozenset[int] = frozenset()`; methods `head_mask(block: int, heads: int) -> Tensor` returning (heads,) floats, 1.0 on / 0.0 off; `block_on(block: int) -> bool`.
  - `TinyGPT.forward(ids, cache=None, trace=None, switches: Switches | None = None)`; `None` means all on.
  - `BlockTrace.attention_added` (tokens, width): what attention really added to each row.
  - `BlockTrace.pattern_strengths` (tokens, patterns): GELU outputs, always recorded.
  - `BlockTrace.feed_forward` keeps its meaning: what really reached the row (zeros if the block is skipped).
  - `BlockTrace.guesses_after_attention`, `BlockTrace.guesses_after_block` (tokens, vocab): probabilities for every token. Last rows equal the existing `guess_after_attention` / `guess_after_block`.

- [ ] **Step 1: Write the failing tests**

In `tests/model/test_switches.py`, using the committed checkpoint (`load_checkpoint(DEFAULT_CHECKPOINT)` from `tiny_transformer.cli`) and prompt "the capital of poland is":

```python
def test_head_mask_marks_off_heads():
    switches = Switches(heads_off=frozenset({(1, 0)}))
    assert switches.head_mask(1, 2).tolist() == [0.0, 1.0]
    assert switches.head_mask(0, 2).tolist() == [1.0, 1.0]

def test_all_on_matches_no_switches():  # torch.equal on scores, both cache entries
def test_block_2_head_1_off_drops_warsaw():
    # probability of "warsaw" for the last token: > 0.6 with all on, < 0.05 with heads_off={(1, 0)}
def test_skipped_block_adds_nothing():
    # blocks_off={1}: trace.blocks[1].attention_added and .feed_forward are all zeros,
    # and final scores equal readout of the row after block 1
def test_skipped_block_still_traces_attention_and_patterns():
    # trace.blocks[1].attention has shape (2, 5, 5) and rows sum to 1; pattern_strengths not all zero
def test_skipped_block_keeps_cache_consistent():
    # cache from a skipped run has keys/values for every token, same shapes as all-on
```

In `tests/model/test_gpt.py` add:

```python
def test_trace_new_field_shapes():
    # 5-token prompt: attention_added (5, 32), pattern_strengths (5, 128),
    # guesses_after_attention and guesses_after_block (5, 29), each row sums to 1
def test_last_row_of_guesses_equals_last_token_guess():
    # torch.allclose(block.guesses_after_block[-1], block.guess_after_block), same for attention
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/model -q`
Expected: FAIL (`switches` module missing, new fields missing).

- [ ] **Step 3: Implement**

- `switches.py` as in Interfaces.
- `Attention.forward(x, cache, trace, head_mask: Tensor | None = None)`: when given, multiply `blend` by `head_mask.view(1, heads, 1, 1)` before joining.
- `Block.add_attention(..., head_mask, on: bool = True)` and `Block.add_feed_forward(..., on: bool = True)`: compute as now; if `on` is False add nothing. Record `attention_added` and `feed_forward` as what was actually added; record `pattern_strengths` from `FeedForward` (give it an optional trace argument or return strengths; keep `forward(x)`'s return unchanged).
- `TinyGPT.forward`: resolve `switches or Switches()`, pass mask and flag per block; add `guesses(x) -> Tensor` (tokens, vocab) next to `guess`, used for the new fields.

- [ ] **Step 4: Run all tests**

Run: `uv run pytest -q`
Expected: all pass, including the 48 existing ones.

- [ ] **Step 5: Commit**

```bash
git add src/tiny_transformer/model tests/model docs/specs/2026-12-10-interactive-page-design.md
git commit -m "feat(tiny-transformer): switches and per-token trace fields"
```

### Task 2: Temperature, generation options, unknown words

**Files:**
- Modify: `src/tiny_transformer/model/generate.py`, `src/tiny_transformer/model/tokenizer.py`
- Test: `tests/model/test_generate.py`, `tests/model/test_tokenizer.py`

**Interfaces:**
- Consumes: `Switches`, `TinyGPT.forward(..., switches=)` from Task 1.
- Produces:
  - `with_temperature(scores: Tensor, temperature: float) -> Tensor`: probabilities of `scores / temperature`; raises `ValueError("temperature must be above 0")` if `temperature <= 0` or not finite.
  - `generate(model, ids, pick=pick_top, use_cache=True, temperature: float = 1.0, switches: Switches | None = None, max_words: int | None = None) -> list[GeneratedToken]`; `max_words` caps the answer length (the context still caps it too).
  - `GeneratedToken.probs: Tensor` (vocab,), the probabilities this pick was made from; declared `field(compare=False)` and last.
  - `PromptError.unknown: list[str]` (empty unless the error is about unknown words); construct as `PromptError(message, unknown=[...])`.

- [ ] **Step 1: Write the failing tests**

```python
def test_temperature_one_equals_probabilities():  # torch.allclose(with_temperature(s, 1.0), probabilities(s))
def test_lower_temperature_sharpens():  # top word's probability at 0.5 > at 1.0 > at 2.0
def test_temperature_must_be_positive():  # pytest.raises(ValueError) for 0, -1, float("nan"), float("inf")
def test_generate_defaults_unchanged():  # same token ids and probabilities as before for the poland prompt
def test_generate_random_same_seed_same_words():
    # two runs with pick=lambda p: pick_random(p, torch.Generator().manual_seed(7)) built once per run -> equal ids
def test_generate_max_words_caps_answer():  # max_words=1 -> exactly 1 token
def test_generate_passes_switches():  # heads_off={(1, 0)} -> first token is not "warsaw"
def test_generated_token_probs_sum_to_one():
def test_unknown_words_listed():  # encode("the capital of mars is") raises PromptError with .unknown == ["mars"]
def test_other_prompt_errors_have_no_unknown():  # empty prompt -> .unknown == []
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/model -q`
Expected: FAIL on the new tests.

- [ ] **Step 3: Implement** as in Interfaces. `generate` uses `with_temperature` in place of `probabilities` and stops at `max_words`.

- [ ] **Step 4: Run all tests**

Run: `uv run pytest -q`
Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add src/tiny_transformer/model tests/model
git commit -m "feat(tiny-transformer): temperature, generation options, unknown words"
```

### Task 3: Runs and payload (no HTTP)

**Files:**
- Create: `src/tiny_transformer/web/__init__.py`, `src/tiny_transformer/web/runs.py`, `src/tiny_transformer/web/payload.py`
- Test: `tests/web/__init__.py`, `tests/web/test_runs.py`, `tests/web/test_payload.py`

**Interfaces:**
- Consumes: Tasks 1–2.
- Produces:
  - `class RunError(ValueError)` with `message: str` and `unknown_words: list[str]`.
  - `@dataclass(frozen=True) class RunOptions`: `prompt: str`, `heads_off: list[tuple[int, int]]` (1-based), `blocks_off: list[int]` (1-based), `temperature: float = 1.0`, `seed: int = 0`.
  - `run_prompt(model: TinyGPT, tokenizer: Tokenizer, options: RunOptions) -> dict`: validates (raises `RunError`), runs with a Trace, returns the run payload below.
  - `generate_words(model, tokenizer, options: RunOptions, words: int, picker: Literal["likeliest", "random"]) -> dict`: returns the generate payload below. "likeliest" uses `pick_top` and temperature 1.0; "random" uses one `torch.Generator().manual_seed(seed)` for the whole request and the given temperature. `words` is capped at the room left.
  - `payload.py`: `rounded(t: Tensor) -> list` (nested lists, 4 decimals) and `top_words(probs: Tensor, tokenizer: Tokenizer, count: int = 5) -> list[dict]` (`{"word", "probability"}`, highest first).
  - `WARNING_WORDS = 7` and the warning text.

Run payload (exact keys; the page relies on them):

```
{
  "prompt": str, "words": [str], "ids": [int], "warning": str | null,
  "embedding": {"token_rows": [[f]], "position_rows": [[f]], "summed": [[f]]},
  "blocks": [ {
      "number": 1, "skipped": bool, "heads_off": [int],          # 1-based
      "query": [[[f]]], "key": [[[f]]], "value": [[[f]]],        # (heads, tokens, head_width)
      "attention": [[[f]]],                                       # (heads, tokens, tokens)
      "attention_added": [[f]], "pattern_strengths": [[f]], "feed_forward_added": [[f]],
      "guesses_after_attention": [[{"word","probability"}]],      # per token, top 5
      "guesses_after_block": [[{"word","probability"}]]
  } ],
  "final": {"temperature": f, "seed": int, "top": [{"word","probability"}],
            "likeliest": str, "random_pick": str}
}
```

Generate payload: `{"prompt": str, "steps": [{"word": str, "probability": f, "top": [...5], "cached_tokens": int, "cache_bytes": int}], "text": str}`.

Validation messages (exact): block out of range → `"Block {n} does not exist. Blocks are numbered 1 to 2."`; head out of range → `"Head {n} does not exist. Heads are numbered 1 to 2."`; temperature → `"Temperature must be above 0."`; prompt errors → the `PromptError` message, with `unknown_words` from `.unknown`.

- [ ] **Step 1: Write the failing tests**

```python
def test_run_poland_top_is_warsaw():  # final.likeliest == "warsaw", final.top[0].probability ≈ 0.658 (abs 0.01)
def test_run_head_off_uses_one_based_numbers():  # heads_off=[(2, 1)] -> warsaw < 0.05; blocks[1].heads_off == [1]
def test_run_both_blocks_skipped_still_renders():  # blocks_off=[1, 2] -> 2 blocks, skipped True, added all zeros, final.top has 5
def test_run_messy_prompt_same_as_clean():  # "  The Capital of POLAND is " -> same ids and final as clean
def test_run_warning_from_seven_words():  # 6 words -> warning None; 7 known words -> warning text
def test_run_unknown_word():  # RunError with unknown_words == ["mars"]
def test_run_rejects_bad_switches():  # block 3, block 0, head 3 -> RunError with the exact messages
def test_run_rejects_bad_temperature():  # 0 and -1 -> "Temperature must be above 0."
def test_run_too_long():  # 16 words -> RunError
def test_generate_likeliest_matches_model_generate():  # same words as generate(model, ids)
def test_generate_random_repeatable():  # seed 3 twice -> same text
def test_generate_cache_bytes():  # every step: cache_bytes == cached_tokens * 512
def test_generate_full_prompt_at_most_one_step():  # 15-word prompt, words=10 -> len(steps) <= 1
def test_payload_is_json_and_rounded():  # json.dumps(run_prompt(...)) works; a sampled float has <= 4 decimals
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/web -q`
Expected: FAIL (module missing).

- [ ] **Step 3: Implement** `payload.py` then `runs.py` as in Interfaces. Convert 1-based to 0-based once, in `runs.py`.

- [ ] **Step 4: Run all tests**

Run: `uv run pytest -q`
Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add src/tiny_transformer/web tests/web
git commit -m "feat(tiny-transformer): web runs and JSON payload"
```

### Task 4: Server, tour data and `tiny serve`

**Files:**
- Create: `src/tiny_transformer/web/app.py`, `src/tiny_transformer/web/tour.py`, `src/tiny_transformer/web/static/index.html` (placeholder: title and a `<div id="app">`; Task 5 fills it)
- Modify: `src/tiny_transformer/cli.py`, `pyproject.toml`, `uv.lock` (via `uv add`)
- Test: `tests/web/test_app.py`, `tests/web/test_tour.py`, `tests/test_cli.py`

**Interfaces:**
- Consumes: `run_prompt`, `generate_words`, `RunOptions`, `RunError` from Task 3.
- Produces:
  - `create_app(model: TinyGPT, tokenizer: Tokenizer) -> FastAPI`.
  - `GET /` → `static/index.html`; `/static/*` → static files.
  - `GET /api/info` → `{"words": [28 words, no "<end>"], "sizes": {"vocab", "width", "blocks", "heads", "patterns", "context"}, "prompt_limit": 15, "default_prompt": "the capital of poland is", "tour": [steps]}`.
  - `POST /api/run` body `{prompt, heads_off: [[b, h]], blocks_off: [b], temperature, seed}` → run payload.
  - `POST /api/generate` body: same plus `words: int = 15` (≥ 1), `picker: "likeliest" | "random" = "likeliest"` → generate payload.
  - Errors: `RunError` and pydantic validation errors → HTTP 400 `{"message": str, "unknown_words": [str]}`. Validation errors get a plain message naming the field.
  - `tour.py`: `TourStep` (frozen dataclass): `id: str`, `view: str`, `block: int | None` (1-based), `title: str`, `caption: str`, `note: PolandNote | None`, `action: dict | None` (switch settings `{"heads_off": [[b, h]], "blocks_off": [b]}` that "Try it" applies). `PolandNote`: `text: str`, `requires: dict` (same shape as action). `TOUR: list[TourStep]` and `tour_json() -> list[dict]`.
  - Views (ids the page uses): `tokens`, `embeddings`, `qkv`, `attention`, `feed_forward`, `guesses`, `pick`, `generate`. The tour has 8 steps in that order.
  - Poland notes (facts checked by tests against the model): attention step (block 2) — "Block 2, head 1 puts almost all of its attention on 'poland'." with an action switching off block 2 head 1; a second note requiring that head off — "With block 2, head 1 off, warsaw falls from 65.8% to 0.4%."; feed-forward step (block 2) — "warsaw is 3.8% before block 2's feed-forward and 65.8% after it."
  - `tiny serve [--port 8000] [--no-open] [--checkpoint PATH]`: loads the checkpoint (same missing-file message as `demo`), picks the port (8000, or a free one if busy), opens the browser after start unless `--no-open`, runs uvicorn on `127.0.0.1`.

- [ ] **Step 1: Write the failing tests**

```python
# test_app.py, with fastapi.testclient.TestClient(create_app(model, tokenizer))
def test_index_served():  # GET / -> 200, text/html
def test_info():  # 28 words, "<end>" absent, prompt_limit == 15, 8 tour steps
def test_run_ok():  # POST /api/run poland -> 200, final.likeliest == "warsaw"
def test_run_unknown_word_400():  # body.unknown_words == ["mars"]
def test_run_bad_switch_400():  # heads_off [[3, 1]] -> 400, message names "Blocks are numbered 1 to 2"
def test_run_bad_temperature_400():  # temperature 0 and "abc" -> 400 with a message, never 500
def test_generate_ok():  # picker random seed 1 -> steps non-empty, cache_bytes == cached_tokens * 512

# test_tour.py
def test_tour_order():  # views == ["tokens","embeddings","qkv","attention","feed_forward","guesses","pick","generate"]
def test_tour_captions_are_prompt_free():  # no caption contains "poland" or "warsaw"
def test_poland_notes_match_the_model():
    # for each note, run the model with note.requires; every percentage in the text is within 0.1 percentage points
    # of the real value (check the three facts above explicitly)

# test_cli.py
def test_serve_calls_uvicorn(monkeypatch):  # patch uvicorn.run and webbrowser.open; host "127.0.0.1"; --no-open skips the browser
def test_serve_missing_checkpoint_fails():  # exit code 2, same message style as demo
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/web tests/test_cli.py -q`
Expected: FAIL.

- [ ] **Step 3: Implement.** `uv add fastapi uvicorn` and `uv add --dev httpx`. Request bodies as pydantic models in `app.py`; one exception handler for `RunError` and one for `RequestValidationError`, both returning the 400 shape. Captions: plain English, one short paragraph each, same meaning as the terminal step text in `walkthrough/steps.py`, true for any prompt. Browser opening: `threading.Timer(1.0, webbrowser.open, [url])`.

- [ ] **Step 4: Run all tests and lint**

Run: `uv run pytest -q && uv run ruff check && uv run ruff format --check && uv run pyrefly check`
Expected: all pass, clean.

- [ ] **Step 5: Commit**

```bash
git add pyproject.toml uv.lock src/tiny_transformer tests
git commit -m "feat(tiny-transformer): tiny serve with run, generate and tour API"
```

### Task 5: The page: diagram, detail views, switches, generation

**Files:**
- Modify: `src/tiny_transformer/web/static/index.html`
- Create: `src/tiny_transformer/web/static/app.js`, `src/tiny_transformer/web/static/style.css`
- Test: `tests/web/test_static.py`

**Interfaces:**
- Consumes: the API and payload shapes from Tasks 3–4 (exact keys above).
- Produces (the page):
  - Top bar: prompt box (default from `/api/info`), Run, Start tour, temperature (number, default 1.0, step 0.1), seed (number, default 0).
  - Left diagram, top to bottom: Tokens; Embeddings; Block 1 and Block 2, each with "Q·K·V", "Attention", "Feed-forward" entries, a toggle per head ("head 1", "head 2") and a "skip block" toggle; Guess per block; Scores → pick; Generate + cache. Off parts are greyed. Any toggle change re-runs.
  - Right panel, one renderer per view id, registered in one object `VIEWS = {tokens: renderTokens, ...}` (the extension seam: a new view is one function plus one entry):
    - tokens: word → id chips.
    - embeddings: per token, token row + position row = summed row, as colour strips (32 cells; diverging colour scale, colour-blind safe).
    - qkv: per head, query/key/value strips per token, for the selected block.
    - attention: heatmap per head (tokens × tokens, row = who looks, column = looked at, percent on hover); an off head shows greyed with "off: not added"; size of what attention added per token.
    - feed_forward: 128 pattern strengths for the selected token as a bar strip; size of what it added; selected block.
    - guesses: top 5 after attention and after each block, for the selected token (click a word in the prompt to select; default last).
    - pick: top 5 bars at the temperature; likeliest word and seeded random pick side by side.
    - generate: "Generate" (picker choice likeliest/random, words up to the room left), steps appear one at a time (~400 ms apart), each with word, probability and cache size "N tokens · B bytes".
  - Messages: error box shows `message`, then the prompt echoed with each of `unknown_words` underlined (a text input cannot underline), then the 28 known words; `warning` shown as a yellow note above the panel.

- [ ] **Step 1: Write the failing test**

```python
def test_page_files_served():
    # GET / contains <script src="/static/app.js"> and <link href="/static/style.css">;
    # GET /static/app.js and /static/style.css -> 200
def test_page_has_no_external_urls():
    # index.html, app.js and style.css contain no "http://" or "https://"
def test_every_tour_view_has_a_renderer():
    # each view id from tour_json() appears as a key in app.js's VIEWS object (string search for "<id>:")
```

- [ ] **Step 2: Run to verify it fails**

Run: `uv run pytest tests/web/test_static.py -q`
Expected: FAIL.

- [ ] **Step 3: Implement** the three files. State in one JS object (`state = {info, run, view, block, token, switches, temperature, seed}`); every change calls `refresh()` which POSTs `/api/run` and re-renders. No libraries; heatmaps and strips as CSS grid divs.

- [ ] **Step 4: Run tests, then check by hand**

Run: `uv run pytest -q`, then `uv run tiny serve`. Check: Poland prompt shows warsaw ≈65.8%; turning off block 2 head 1 drops it to ≈0.4% and greys that head; "mars" shows the error and underline; 7 words shows the warning; generate shows cache growing 512 bytes per token.

- [ ] **Step 5: Commit**

```bash
git add src/tiny_transformer/web/static tests/web/test_static.py
git commit -m "feat(tiny-transformer): interactive page"
```

### Task 6: Tour mode and README

**Files:**
- Modify: `src/tiny_transformer/web/static/app.js`, `src/tiny_transformer/web/static/style.css`, `README.md`
- Test: `tests/web/test_static.py`

**Interfaces:**
- Consumes: `tour` from `/api/info` (Task 4), `VIEWS` and `state` (Task 5).
- Produces:
  - "Start tour" sets the prompt to the default, turns every switch on, runs, and shows step 1.
  - A caption box over the detail panel: "Step N of 8", title, caption, Back / Next / End tour. Each step selects its `view` (and `block` when set) and highlights that box in the diagram.
  - Poland note shown, marked "about the Poland prompt", only when the prompt (trimmed, lowercased, single-spaced) is "the capital of poland is" and the current switches equal the note's `requires`. Otherwise hidden.
  - "Try it" button when the step has an `action`: applies those switches and re-runs.
  - Changing prompt or switches mid-tour keeps the tour open; notes hide or show by the rule above.
  - README: a "Interactive page" section: `uv run tiny serve`, what the page shows, the tour, the switches, and the same caveats as the terminal (28 words, 7+ words guesswork, Italy).

- [ ] **Step 1: Write the failing test**

```python
def test_tour_ui_present():
    # app.js contains "Start tour" handler text and the strings "Step ", "Try it", "about the Poland prompt"
def test_readme_mentions_serve():
    # README.md contains "uv run tiny serve"
```

- [ ] **Step 2: Run to verify it fails**

Run: `uv run pytest tests/web/test_static.py -q`
Expected: FAIL.

- [ ] **Step 3: Implement** tour mode and the README section.

- [ ] **Step 4: Run tests, then walk the tour by hand**

Run: `uv run pytest -q && uv run ruff check && uv run pyrefly check`, then `uv run tiny serve` and go through all 8 steps: notes appear only on the Poland prompt, "Try it" on the attention step drops warsaw to ≈0.4% and the second note appears; editing the prompt hides the notes.

- [ ] **Step 5: Commit**

```bash
git add src/tiny_transformer/web/static README.md tests/web/test_static.py
git commit -m "feat(tiny-transformer): guided tour and README"
```
