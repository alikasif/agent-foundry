# Tiny Transformer: interactive page (design)

Date: 2026-12-10. Phase 2 of `tiny-transformer`. Phase 1 (terminal walkthrough) is
in `2026-12-07-tiny-transformer-design.md` and on branch `feat/tiny-transformer`
(PR #16). This work branches from it as `feat/tiny-transformer-web`.

## Intent

The owner wants to show colleagues, who are engineers, how GPT works. The terminal
demo works when the owner drives it. The page lets a colleague go through it
**alone, with guidance**: clone the repo, run one command, then follow a tour or
poke at the model freely. The page shows the same real trained model as the
terminal demo, nothing simulated.

## Goals

- `uv run tiny serve` starts a local server and opens the page in the browser.
- The whole model is always visible as a stack of boxes; clicking a box shows that
  step in detail (layout B, chosen by the owner).
- A tour walks the same 8 steps as the terminal demo, in order, one caption each.
- The colleague can type a prompt from the 28 words, run it, and:
  1. generate word by word and watch the cache grow;
  2. change temperature and seed and see how probabilities become a pick;
  3. switch off any head or skip any block and re-run (the owner chose this level).
- Every number on the page comes from the real model's forward pass.

## Non-goals

- No hosting, no static export, no browser-side copy of the model (owner chose the
  local Python server: "these are engineers").
- No training from the page. No new vocabulary or corpus.
- No accounts, no saving sessions, no multi-user.
- No mobile layout; a laptop browser is the target.

## Anti-goals (a failure even if it works)

- A page that shows numbers the model did not produce, or captions that claim more
  than the model does (for example Italy does not follow the article's story; the
  page must not pretend it does).
- A wall of numbers with no guidance: a first-timer must know where to start.
- Something a colleague cannot start: needing Node, a build step, or anything
  beyond `uv`.

## Constraints

- Python 3.13, `uv` only. Lives inside `tiny-transformer/`, same package.
- Server: FastAPI + uvicorn (owner's pick of approach C, framework is my call).
- Page: plain HTML, CSS and JavaScript files served by FastAPI. No framework, no
  build step, no CDN (works offline).
- Binds to `127.0.0.1` only.
- The model's maths does not change. The terminal demo must keep working and keep
  its current output.
- Model facts that hold: vocab 29 (28 typeable + `<end>`), context 16, 2 blocks,
  2 heads, width 32, 128 patterns, checkpoint `checkpoints/tiny.pt`.

## Approaches considered

How it runs (owner picked C):

- **A. Model runs in the browser** from exported weights: one shareable file, but the
  maths exists twice and needs parity tests.
- **B. Precomputed answers** for ~30 fixed prompts: simplest, but no own prompts,
  feels like a slideshow.
- **C. Local Python server + page (chosen):** the real PyTorch model, no second
  copy of the maths. Cost: the colleague clones the repo and has `uv`. Fine for
  engineers.

Layout (owner picked B):

- A. Guided tour, one step per screen: clear order, hides how steps connect.
- **B. Whole model as a diagram + detail panel + "Start tour" (chosen):** structure
  always visible, tour gives first-timers an order, any part reachable.
- C. One scrolling story: easy to build, long.

What can be changed (owner picked level 3): look + generate; + temperature/seed;
**+ switch off heads / skip blocks (chosen)**. Reason: switching off block 2 head 1
drops every capital to about 0%, which proves what that head does.

## The page

```
[ the capital of poland is ]  ▶ Run   ★ Start tour      temp [1.0]  seed [0]
┌─────────────────────────┐  ┌───────────────────────────────────────────┐
│ tokens                  │  │ Block 2 · attention                        │
│ embeddings              │  │ caption in plain English                   │
│ block 1  attn  ffn      │  │ heatmap / bars / tables                    │
│ ▶block 2 attn  ffn      │  │                                            │
│   heads: [h0 on][h1 off]│  │                                            │
│ scores → pick           │  │ ◀ prev   step 4 of 8   next ▶ (tour only)  │
│ generate + cache        │  │                                            │
└─────────────────────────┘  └───────────────────────────────────────────┘
```

Left, the diagram, top to bottom: tokens, embeddings, block 1 (attention,
feed-forward), block 2 (attention, feed-forward), scores and pick, generate and
cache. Each block box has an on/off toggle per head and a "skip block" toggle.
Switched-off parts are drawn greyed out. Changing a toggle re-runs the prompt.

Right, the detail panel for the selected box:

| Box | Shows |
|-----|-------|
| Tokens | each word and its id |
| Embeddings | word row + place row = summed row, per token, as small colour strips |
| Q · K · V | query, key, value per head per token |
| Attention | heatmap per head (tokens × tokens); what attention added to each row (size) |
| Feed-forward | the 128 pattern strengths for the selected token; what it added |
| Guess per block | top guesses after each attention and each block (logit lens), for any token the user selects, not only the last |
| Scores → pick | top probabilities at the chosen temperature, and the word picked with the seed |
| Generate + cache | step through generation one word at a time; cache size per step (512 bytes per token) |

Tour: "Start tour" selects each box in order through the 8 terminal steps, adds a
caption box with Back/Next, and starts on the prompt "the capital of poland is". A
tour step may suggest an action ("now switch off block 2 head 1 and press Run").
Captions reuse the meaning of the terminal demo's text; wording can be shortened.

Input rules: words outside the 28 are named in an error that lists the 28, and the
page underlines them in the prompt box (nothing runs, so the Tokens box shows no
partial result). Prompts of 7+ words show a warning that position rows 6–15 are
untrained, so answers are guesswork. The prompt limit is the tokenizer's existing
one, context − 1 = 15 words, leaving room for at least one answer word; longer
prompts are refused with a clear message. Generation stops when the context is
full or `<end>` is picked.

Numbering (my call): the page and captions count blocks and heads from 1, as the
terminal does ("block 2, head 1"). The API uses the same 1-based numbers; the
server converts to indices. So "block 2 head 1" is index (1, 0).

Picking a word (my call, matches the terminal):

- The Scores → pick box shows the likeliest word and the word a seeded random pick
  gives at the chosen temperature, side by side, as terminal step 7 does.
- Generation has a picker: "likeliest" (default, matches terminal step 8) or
  "random". Random uses one generator seeded once per generate request, so the
  same seed gives the same sentence. Temperature applies to random picks and to
  the probabilities shown; "likeliest" ignores it.

Switched-off parts on screen (my call, keeps to the anti-goal): a switched-off head
or skipped block still computes (the model really does produce its attention
pattern), so the heatmap is shown, greyed and labelled "off: not added". Every
"what it added" view and every guess shows what really reached the row: zeros
for the switched-off part. The page never shows an effect that did not happen.

Tour and changes (my call):

- "Start tour" sets the prompt to "the capital of poland is" and turns every
  switch on.
- Captions stay true for any prompt, like the terminal's. Poland-specific notes
  are separate, marked "about the Poland prompt", and shown only while that prompt
  and the tour's expected switches are in place.
- A suggested action has a "Try it" button that applies it (for example switches
  off block 2 head 1 and re-runs); the user can also do it by hand.
- The user may change the prompt or switches mid-tour. The tour keeps going, and
  the Poland notes hide until the inputs match again.

## Server

`uv run tiny serve [--port N] [--no-open] [--checkpoint PATH]`. Loads the checkpoint
once, serves the page, opens the browser unless `--no-open`.

JSON API (all stateless; the model runs per request, it is tiny):

- `GET /api/info`: the 28 words, model sizes, the 8 tour steps' ids and titles.
- `POST /api/run` with `{prompt, heads_off, blocks_off, temperature, seed}`:
  the full trace for the prompt as JSON, plus top guesses and the pick.
  `heads_off` is a list of `[block, head]`; `blocks_off` a list of block numbers.
- `POST /api/generate` with the same fields plus `words` (how many to add, up to the
  room left in the context) and `picker` (`"likeliest"` or `"random"`): runs the
  real cached generation and returns one record per step: the word picked, top
  probabilities, cache size in tokens and bytes.

Errors return 400 with `{message, unknown_words}`; the page shows the message as is
and underlines the unknown words.

## Model changes

1. **Trace gets three fields** (filled only when tracing):
   - per block, `attention_added` (tokens, width): what attention added to each row;
   - per block, `pattern_strengths` (tokens, patterns): GELU outputs;
   - guesses for every token, not only the last: `guesses_after_attention` and
     `guesses_after_block` (tokens, vocab) are added as new fields. The last-token
     `guess_after_attention` and `guess_after_block` are kept, so the terminal demo
     is unchanged.
2. **Switches**, a new small type in its own module: which heads are off and which
   blocks are skipped. `forward` takes it as an optional argument; default is all
   on, so training and the terminal demo are unchanged.
   - Head off: that head's blend is set to zero before the heads are joined.
   - Block skipped: the block still runs (so the cache stays consistent and the
     trace is still recorded) but adds nothing to the row.
3. **Temperature** for sampling: scores are divided by the temperature before
   probabilities. Default 1.0 keeps today's behaviour. Temperature must be > 0.

## Structure

```
tiny-transformer/src/tiny_transformer/
├── cli.py               # + `tiny serve`; no logic
├── model/               # tokenizer, gpt, trace, generate, checkpoint, + switches
├── training/            # unchanged
├── walkthrough/         # unchanged apart from reading the last row of guesses
└── web/
    ├── __init__.py
    ├── app.py           # FastAPI routes; builds the app around a loaded model
    ├── payload.py       # Trace and generation records -> plain JSON-ready dicts
    ├── tour.py          # the 8 tour steps: id, title, caption, suggested action
    └── static/          # index.html, app.js, style.css
tests/ mirrors src (tests/web/ uses FastAPI's TestClient).
```

Dependency direction: `cli` → `web`, `walkthrough`, `training` → `model`. `web`
never imports `walkthrough` or `training`. `model` imports nothing of ours above it.

Extension seam: a new detail view is a new box entry in the page's view registry in
`app.js` plus, if it needs new data, a new payload field; core model code is not
touched. A new tour step is one entry in `tour.py`.

## What must be tested

- Switches: with all on, results equal today's exactly; block 2 head 1 (index 1, 0)
  off drops "warsaw" after "the capital of poland is" below 5% (checked: 65.8% →
  0.4%); a skipped block adds zero; a switched-off head's attention is still traced.
- Generation: "likeliest" matches today's `generate`; "random" with the same seed
  gives the same words twice.
- Trace: new fields have the stated shapes; the last row of the per-token guesses
  equals today's last-token guess.
- Temperature: 1.0 equals today; lower temperature makes the top word more likely.
- Payload: every field is JSON-serialisable; numbers are rounded to a fixed number
  of decimals (my call: 4) to keep responses small.
- API: unknown word → 400 naming the word; too long → 400; 7+ words → warning flag
  in the response; generate returns cache bytes = tokens × 512.
- Terminal demo output unchanged (existing tests stay green).

## Left to the builder

- Colours, fonts and exact visual style of the page (clean, readable, colour-blind
  safe for heatmaps).
- How embeddings and Q/K/V are drawn (strips, tables, or both).
- Exact caption wording, as long as it stays true to the model.
- Port default (my call: 8000, fall back to a free port if taken).
