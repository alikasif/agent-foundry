# tiny-transformer

A very small GPT, really trained, that shows how a transformer turns text into a next
word. It has 2 blocks and 26,912 learned numbers (GPT-2 small has about 124 million),
and it learned from 72 toy sentences about the capitals of eight countries. You can read
all of its code in an afternoon, and watch it work in a terminal demo.

Two ways to use it:

- Read the code, line by line.
- Run the demo to explain GPT to someone, one step at a time.

## Quick start

You need Python 3.13 and [uv](https://docs.astral.sh/uv/). From this folder:

```
uv sync
uv run tiny demo
```

Press Enter to move to the next step, Ctrl+C to quit. More ways to run it:

```
uv run tiny demo "the capital of japan is"    # another prompt
uv run tiny demo --no-pause                   # all 8 steps at once
uv run tiny demo --seed 1                     # other random picks in step 7
```

The prompt must use only the 28 words the model knows. A wrong word gives a message
that lists them. The 29th entry, `<end>`, marks the end of a sentence and cannot be
typed. The prompt can be at most 15 words long, so that there is room for at least one
word of answer. The demo shows the same numbers on every run: it loads the saved
weights in `checkpoints/tiny.pt` and uses a fixed seed.

## Interactive page

```
uv run tiny serve
```

This opens a page in your browser, served only on your own machine (`127.0.0.1`, port
8000, or a free port if that one is taken; `--port N` picks one, `--no-open` skips
opening the browser). It runs the same trained model, and works offline. Type a prompt
and press Run.

- **The model, top to bottom** (left). Click a box to see it: tokens, embeddings, then
  per block the query/key/value rows, attention and feed-forward, then the guess per
  block, the pick, and generate. Every number comes from the real model.
- **Click a word in the prompt** (the row of word buttons above the detail panel) to
  choose which token the guesses and feed-forward views show. The default is the last
  word.
- **Switches.** Each block has a switch for each head and one to skip the whole block.
  A switched-off part adds nothing, and the guesses show what really reached the row.
  Its attention pattern is still drawn, marked "off: not added".
- **Temperature and seed** change the random pick, and temperature also reshapes the
  probabilities of the final guess.
- **Generate** adds words one at a time and shows the KV cache: 512 bytes per token
  (the keys and values of both blocks, 32-bit numbers), so the cache grows by 512 bytes
  with each token.
- **Start tour** walks the same 8 steps as the terminal demo. It sets the default
  prompt, turns every switch on and runs. Each step has a caption that is true for any
  prompt, and a "Try it" button on the attention step that switches off block 2 head 1
  and runs again. Notes marked "about the Poland prompt" appear only while the prompt
  is "the capital of poland is" and the switches (and temperature, where a note needs
  it) are the ones the note was checked with. Edit the prompt, a switch or the
  temperature and those notes hide again; the tour stays open.

The same limits as the terminal demo apply. The prompt must use only the 28 words the
model knows and be at most 15 words long. Places 6 to 15 were never used in training, so
a prompt of 7 or more words is guesswork, and the page says so. The notes about
block 2 head 1 hold for the Poland prompt only. Italy, for one, does not follow the
textbook story (attention fetches the country, feed-forward recalls the capital):
attention has already put `rome` at 79.7% before feed-forward runs (see "What the
trained model really does").

## Reading order

Every file is short and has a docstring at the top that says what it is for.

1. `src/tiny_transformer/model/tokenizer.py`: words to ids and back.
2. `src/tiny_transformer/model/gpt.py`: the model. Read it top to bottom. Every weight
   is a plain table and the math is written with `@`. The shapes are in the comments.
   `TinyGPT.forward` at the end puts the pieces together.
3. `src/tiny_transformer/model/generate.py`: turning scores into a picked word, the
   loop that writes an answer, and the KV cache.
4. `src/tiny_transformer/training/train.py`: how the numbers were learned. The
   sentences are in `training/corpus.py`.

Two more files, only when you want them: `model/trace.py` (what a pass records) and
`walkthrough/steps.py` (the demo text; it does none of the model's math).

## The demo, one talking point per step

Each step names the function it shows, so you can open that code next to the screen.

1. **Tokens** (`Tokenizer.encode`). The model never sees letters. Each word becomes an
   id, a position in a list of 29 words.
2. **Embeddings** (`TinyGPT.forward`). Each id picks a row of 32 numbers, and its place
   in the sentence picks another row. The model adds them, and the demo shows the sum.
   Nobody wrote these numbers; training moved the ones it used. The longest training
   sentence has 6 words, so places 6 to 15 (the demo counts from 0) were never used in
   training and stay close to their random start. A prompt longer than 6 words works,
   but what the model does with it is guesswork.
3. **Query, key, value** (`Attention.forward`). Each token makes three rows from its
   own: what it looks for, what it offers, what it hands over.
4. **Attention** (`Attention.forward`). The last token compares its query with every key
   and gets a share for each earlier token. The grid shows those shares for every head.
5. **Feed-forward** (`FeedForward.forward`). Each token, on its own, matches 128
   learned patterns and adds what they recall. The demo shows a peek at the guess
   before and after.
6. **Guess per block** (`TinyGPT.guess`). The guess forms block by block. Earlier ones
   are labelled "what the model would say if it stopped here". They are peeks, not
   real outputs: the model has one real output, at the end.
7. **Pick a word** (`pick_top`). Scores become probabilities (softmax). Taking the top
   word always gives the same answer. Picking at random, five times with a fixed seed,
   shows why a chatbot can answer the same question differently.
8. **Repeat** (`generate`). The picked word joins the text and the model runs again,
   until `<end>`. The KV cache keeps the keys and values of earlier tokens, so only the
   newest word is fed in after the first pass. The demo prints the cache size.

The peeks in steps 5 and 6 are what researchers call a logit lens: the half-finished
row is read out with the same final readout as the real output (`TinyGPT.readout`).
They are a rough view, not proof of what is inside the row.

## How big it is

| | Tiny | GPT-2 small |
|---|---|---|
| Vocabulary | 29 words | 50,257 |
| Numbers per token | 32 | 768 |
| Blocks | 2 | 12 |
| Heads per block | 2 | 12 |
| Feed-forward patterns | 128 | 3,072 |
| Context window | 16 tokens | 1,024 |
| Learned numbers | 26,912 | about 124 million |
| KV cache per token (32-bit numbers) | 512 bytes | 73,728 bytes |

The layout is GPT-2's. The sizes are what is shrunk.

## Retrain

```
uv run tiny train
```

It takes under a minute on a CPU (48 seconds on one Windows machine) and overwrites
`checkpoints/tiny.pt`. Use `--checkpoint PATH` to save somewhere else. The loss ends
near 0.365, which is the entropy of the training sentences: it cannot go lower, because
the data itself is uncertain. After "the capital of poland is", the data says the
capital 3 times out of 5, and `old` and `big` once each. A model that has learned this
gives the capital a probability of about 0.6, not 1. The trained model gives 0.64 to
0.66: close to 0.6, but not equal.

Retrained weights can differ in the third decimal on another machine.

## What the trained model really does

The textbook story is that attention fetches the country ("poland") and feed-forward
recalls what goes with it ("warsaw"). This model does part of that. The numbers below
are copied from `uv run tiny demo "the capital of poland is"`, then checked against all
eight countries.

**Block 1 attention does not pick anything out.** No head gives any token more than
about 30%:

```
           block 1                   block 2
           head 1       head 2       head 1       head 2
  the      █        9%  █       15%           0%  ██      27%
  capital  █       16%  █       12%           0%  ██      25%
  of       ██      26%  █       19%           0%  █       21%
  poland   █       23%  ██      27%  ██████ 100%  ██      27%
  is       ██      26%  ██      27%           0%           1%
```

**Block 1 feed-forward does not recall the capital either.** It moves the guess from
the last word itself (`is`, 99.7%) to the filler words, and the capital stays near 0%:

```
Block 1, last token
  peek after attention            peek after feed-forward
  is        99.7% ████████        big       55.1% ████
  tokyo      0.1%                 old       44.4% ████
```

**Block 2, head 1 is the one that finds the country.** It gives 95% to 100% of its look
to the country word, for all eight countries. Head 2 is not a specialist: it spreads
its look (22% to 57% on the country).

**The capital arrives in block 2, and not only through feed-forward.** For poland the
textbook split holds: after attention the peek still says `big` and `old`, and
`warsaw` has 3.8%. Feed-forward then lifts it to 65.8%:

```
Block 2, last token
  peek after attention            peek after feed-forward
  big       45.9% ████            warsaw    65.8% █████
  old       39.3% ███             big       17.1% █
  cairo      7.7% █               old       17.0% █
  warsaw     3.8%                 cairo      0.0%
  capital    2.1%                 delhi      0.0%
```

But for other countries, attention has already put the capital into the row. Probability
of the right capital in the peek, per prompt `the capital of X is`:

| Country | Block 2 head 1 on the country | Capital after block 2 attention | After block 2 feed-forward |
|---|---|---|---|
| poland | 100% | 3.8% | 65.8% |
| france | 99% | 12.8% | 64.0% |
| italy | 99% | 79.7% | 64.5% |
| spain | 95% | 83.6% | 64.2% |
| japan | 98% | 61.2% | 65.0% |
| egypt | 97% | 89.2% | 65.5% |
| india | 100% | 49.7% | 63.6% |
| peru | 100% | 4.5% | 63.6% |

Try `uv run tiny demo "the capital of italy is" --no-pause` and look at steps 5 and 6:
there, feed-forward takes `rome` from 79.7% down to 64.5% and gives `old` and `big`
17.7% each.

So block 2 feed-forward does not simply "recall the capital". Whatever attention brought
in, the row ends with about 64% to 66% on the capital and 17% to 18% each on `old` and
`big`. That is close to the training sentences: 3 of 5 name the capital, and 1 of 5 each
say `old` and `big`. These peeks cannot prove what the patterns store, but they suggest
that attention finds the country (and often starts the capital), and that feed-forward
settles how sure the model is. This model does not split the work as neatly as the
textbook story says.

For a prompt that is not "the capital of X is", the demo shows whatever the model does
there. For example, `warsaw is the capital of poland` ends in `<end>` with probability
1.0, because that is how the training sentences of this shape end.

## Checks

```
uv run ruff format .
uv run ruff check .
uv run pyrefly check
uv run pytest
```

The tests include one that checks the committed weights rank the right capital first
for every country, and one that runs `demo --no-pause` on a console that cannot print
the bar character.
