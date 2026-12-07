"""The eight steps of the demo, written out as text.

Every number on screen comes from one recorded pass of the model (the Trace), or from
`generate`, `pick_top` and `pick_random`. This file only lays it out: it does none
of the model's math, so what you see is what the model computed.

Prompt-specific claims ("the model looks at poland") do not belong here, because the
text must stay true for any prompt. The README holds those, next to the output they
come from.
"""

import textwrap
from collections.abc import Callable
from dataclasses import dataclass

import torch
from torch import Tensor

from tiny_transformer.model.generate import END_ID, generate, pick_random, pick_top
from tiny_transformer.model.gpt import TinyGPT, probabilities
from tiny_transformer.model.tokenizer import Tokenizer
from tiny_transformer.model.trace import Trace

WIDTH = 88
"""No line on screen is longer than this."""

BAR = 20
"""How many characters a bar of 100% takes, when guesses are listed in one column."""

SMALL_BAR = 8
"""The same, when two lists of guesses sit side by side."""

SHOWN_NUMBERS = 6
"""How many numbers of a row of numbers are printed before the "..."."""

GUESSES = 5
"""How many guesses are listed."""

PICKS = 5
"""How many random picks step 7 shows."""


@dataclass(frozen=True)
class Demo:
    """Everything a step needs: the model, the prompt, and one recorded pass."""

    model: TinyGPT
    tokenizer: Tokenizer
    ids: list[int]
    trace: Trace
    seed: int
    """Decides the random picks in step 7, so every run shows the same ones."""


def make_demo(model: TinyGPT, tokenizer: Tokenizer, prompt: str, seed: int = 0) -> Demo:
    """Encode the prompt and run the model once, recording a Trace.

    Raises PromptError if the prompt is empty, has an unknown word, or leaves no room
    in the context window for even one word of answer.
    """
    ids = tokenizer.encode(prompt, limit=model.config.context - 1)
    trace = Trace()
    with torch.no_grad():
        model(torch.tensor([ids]), trace=trace)
    return Demo(model, tokenizer, ids, trace, seed)


def random_picks(demo: Demo, count: int = PICKS) -> list[int]:
    """Pick `count` words at random from the final probabilities, with the seed."""
    probs = probabilities(demo.trace.scores)  # (vocab,)
    generator = torch.Generator().manual_seed(demo.seed)
    return [pick_random(probs, generator) for _ in range(count)]


# --- Small helpers that turn numbers into text ---------------------------------------


def paragraph(text: str) -> str:
    """Wrap a sentence or two so that no line is too long."""
    return textwrap.fill(text, width=WIDTH)


def bar(share: float, width: int) -> str:
    """A row of blocks. A share of 1.0 fills `width` characters."""
    return "█" * round(share * width)


def numbers(row: Tensor) -> str:
    """The first few numbers of a row, then how many there are in all."""
    shown = " ".join(f"{value:+.2f}" for value in row[:SHOWN_NUMBERS].tolist())
    return f"{shown} ... ({row.numel()} numbers)"


def top_guesses(probs: Tensor) -> list[tuple[int, float]]:
    """The most likely words, as (id, probability), best first."""
    best = probs.topk(min(GUESSES, probs.numel()))
    return list(zip(best.indices.tolist(), best.values.tolist()))


def guess_text(word: str, share: float, bar_width: int) -> str:
    """One guess as `word  65.8% ███████`."""
    return f"{word:<9}{share:>6.1%} {bar(share, bar_width)}"


def guess_lines(demo: Demo, probs: Tensor, bar_width: int) -> list[str]:
    """The top guesses for `probs`, one line each."""
    words = demo.tokenizer.words
    return [guess_text(words[i], s, bar_width) for i, s in top_guesses(probs)]


def last_word(demo: Demo) -> str:
    """The last word of the prompt: the one the model continues from."""
    return demo.tokenizer.words[demo.ids[-1]]


def counted(amount: int, noun: str) -> str:
    """`1 token`, `5 tokens`."""
    return f"{amount} {noun}" + ("" if amount == 1 else "s")


def block_label(number: int) -> str:
    """Blocks are counted from 0 in the code and from 1 on screen."""
    return f"block {number + 1}"


# --- The eight steps. Each takes the Demo and returns the text to print -------------


def render_tokens(demo: Demo) -> str:
    """Step 1: words to ids."""
    lines = [
        paragraph(
            "The model cannot read letters. It reads ids: one whole number for every "
            "word it knows. A word turned into an id is called a token."
        ),
        "",
        "  place  word        id",
    ]
    for place, number in enumerate(demo.ids):
        word = demo.tokenizer.words[number]
        lines.append(f"  {place:<7}{word:<12}{number}")
    known = len(demo.tokenizer.words)
    lines += [
        "",
        paragraph(
            f"This model knows {known} words. Id 0 is <end>, a made-up word that marks "
            "the end of a sentence. Real GPTs cut text into word pieces; this one "
            "uses whole words, to keep the list short."
        ),
    ]
    return "\n".join(lines)


def render_embeddings(demo: Demo) -> str:
    """Step 2: a row of numbers for the word, and one for its place."""
    trace = demo.trace
    width = trace.token_rows.shape[1]
    lines = [
        paragraph(
            f"Give each token two rows of {width} numbers: a word row, which says "
            "which word it is, and a place row, which says where it sits. The model "
            "adds the two, number by number. The sum is the token's embedding, the "
            "row that goes into the first block."
        ),
        "",
    ]
    for place, number in enumerate(demo.ids):
        word = demo.tokenizer.words[number]
        lines.append(f"  {place}  {word}")
        lines.append(f"       word row   {numbers(trace.token_rows[place])}")
        lines.append(f"       place row  {numbers(trace.position_rows[place])}")
        lines.append(f"       sum        {numbers(trace.embedding[place])}")
    lines += [
        "",
        paragraph(
            "Each number is rounded to two decimals on its own, so a sum can differ "
            "by 0.01 in the last digit from the two rows added by hand."
        ),
        "",
        paragraph(
            "Because of the place row, the same word at a different place becomes a "
            "different row. Nobody chose these numbers: they started random, and "
            "training moved the ones it used."
        ),
    ]
    return "\n".join(lines)


def render_query_key_value(demo: Demo) -> str:
    """Step 3: the three rows each token makes, for one head."""
    block = demo.trace.blocks[0]
    query = block.query[0, -1]  # head 0, last token: (head_width,)
    key = block.key[0, -1]
    value = block.value[0, -1]
    heads = demo.model.config.heads
    tokens = block.key.shape[1]
    lines = [
        paragraph(
            "Each token makes three new rows from its own row: a query (what it is "
            "looking for), a key (what it offers) and a value (what it hands over if "
            "chosen)."
        ),
        "",
        paragraph(
            f'Shown for the last token, "{last_word(demo)}", in block 1, head 1. '
            f"A head is one small attention unit; each block has {heads} of them, "
            "each with "
            f"its own tables. A head reads all {demo.trace.embedding.shape[1]} "
            f"numbers of a token and makes rows of {query.numel()} from them."
        ),
        "",
        f"  query  {numbers(query)}",
        f"  key    {numbers(key)}",
        f"  value  {numbers(value)}",
        "",
        paragraph(
            f"Every token gets its own key and value ({tokens} in all). Step 4 "
            "compares this query with every key. (Before this, the row is rescaled to "
            "a steady size, a tidy-up called layer norm.)"
        ),
    ]
    return "\n".join(lines)


def render_attention(demo: Demo) -> str:
    """Step 4: how much the last token looks at each token, per block and head."""
    blocks = demo.trace.blocks
    heads = demo.model.config.heads
    words = [demo.tokenizer.words[number] for number in demo.ids]
    label_width = max(len(word) for word in words) + 2
    cell_width = 13

    def cell(share: float) -> str:
        return f"{bar(share, 6):<6} {share:>4.0%}".ljust(cell_width)

    lines = [
        paragraph(
            f'Decide how much the last token, "{last_word(demo)}", looks at each '
            "token. A query that matches a key means a bigger share. Attention is this "
            "looking, and each head makes its own shares."
        ),
        "",
    ]
    block_row = " " * (2 + label_width)
    head_row = " " * (2 + label_width)
    for number in range(len(blocks)):
        block_row += block_label(number).ljust(heads * cell_width)
        for head in range(heads):
            head_row += f"head {head + 1}".ljust(cell_width)
    lines += [block_row.rstrip(), head_row.rstrip()]
    for place, word in enumerate(words):
        row = f"  {word:<{label_width}}"
        for block in blocks:
            for head in range(heads):
                row += cell(float(block.attention[head, -1, place]))
        lines.append(row.rstrip())

    focus = max(
        (
            (float(block.attention[head, -1].max()), number, head)
            for number, block in enumerate(blocks)
            for head in range(heads)
        )
    )
    share, number, head = focus
    place = int(blocks[number].attention[head, -1].argmax())
    lines.append("")
    if len(words) > 1:
        most_focused = (
            f"Most focused: {block_label(number)}, head {head + 1}, gives {share:.0%} "
            f'of its look to "{words[place]}".'
        )
        lines += [most_focused, ""]
    lines += [
        paragraph(
            "The shares of one head add up to 100%. A token may look at itself and "
            "at earlier tokens, never at later ones. Each head then takes a blend of "
            "the value rows, weighted by these shares. The blends of all heads are "
            "joined, passed through one more table, and added to the token's row. "
            "Added, not swapped in: what the row already held stays."
        ),
    ]
    return "\n".join(lines)


def render_feed_forward(demo: Demo) -> str:
    """Step 5: what feed-forward adds, and how it changes the guess."""
    patterns = demo.model.config.patterns
    lines = [
        paragraph(
            f"Let each token, on its own, match itself against {patterns} learned "
            "patterns. The patterns that match recall an answer, and the answer is "
            "added to its row. This is the feed-forward step. It is shown here for "
            "the last token."
        ),
        "",
        paragraph(
            "Below is a peek at what the model would guess just before and just after "
            "this step. It is not a real output: the model gives one real answer, at "
            "the very end. "
            "To peek, we read the half-finished row the way the final readout would "
            "(researchers call this a logit lens). Early on, the row may still look "
            "mostly like the last word itself."
        ),
    ]
    for number, block in enumerate(demo.trace.blocks):
        before = guess_lines(demo, block.guess_after_attention, SMALL_BAR)
        after = guess_lines(demo, block.guess_after_block, SMALL_BAR)
        lines += [
            "",
            f"{block_label(number).capitalize()}, last token",
            f"  {'peek after attention':<32}peek after feed-forward",
        ]
        for left, right in zip(before, after):
            lines.append(f"  {left:<32}{right}")
        added = block.feed_forward[-1]
        lines.append(f"  added by feed-forward: {numbers(added)}")
    lines += [
        "",
        paragraph(
            "The patterns and answers were learned from the training sentences. "
            "Nobody wrote them. The README says what this model learned."
        ),
    ]
    return "\n".join(lines)


def render_guess_per_block(demo: Demo) -> str:
    """Step 6: the guess after each block, as it forms."""
    blocks = demo.trace.blocks
    last = len(blocks) - 1
    winner = int(demo.trace.scores.argmax())
    lines = [
        paragraph(
            "Watch the guess form, block by block. After each block we read out the "
            "row again. Only the last readout is the model's real output."
        ),
    ]
    for number, block in enumerate(blocks):
        if number == last:
            note = "this is the model's real output"
        else:
            note = "what the model would say if it stopped here (a peek)"
        lines += [
            "",
            f"After {block_label(number)}, {note}",
        ]
        lines += [
            f"  {line}" for line in guess_lines(demo, block.guess_after_block, BAR)
        ]
    winner_word = demo.tokenizer.words[winner]
    progress = ", ".join(
        f"{float(block.guess_after_block[winner]):.1%} after {block_label(number)}"
        for number, block in enumerate(blocks)
    )
    lines += [
        "",
        f'Final winner, "{winner_word}": {progress}.',
    ]
    return "\n".join(lines)


def render_pick(demo: Demo) -> str:
    """Step 7: scores to probabilities, then pick a word."""
    scores = demo.trace.scores  # (vocab,)
    probs = probabilities(scores)  # (vocab,)
    words = demo.tokenizer.words
    top = top_guesses(probs)
    lines = [
        paragraph(
            f"The model ends with one score for each of its {len(words)} words. Turn "
            "the scores into probabilities, then pick a word."
        ),
        "",
        paragraph(
            "A score can be any number; a higher one means a likelier word. To make "
            "probabilities, every score is made positive (with exp) and divided by "
            "the total, so that all the probabilities add up to 100%. This is called "
            "softmax."
        ),
        "",
        "  word      score  probability",
    ]
    for number, share in top:
        score = float(scores[number])
        lines.append(
            f"  {words[number]:<9}{score:>6.1f}  {share:>6.1%} {bar(share, BAR)}"
        )
    rest = 1.0 - sum(share for _, share in top)
    lines.append(f"  the other {len(words) - len(top)} words together: {rest:.1%}")

    picked = pick_top(probs)
    chosen = [words[number] for number in random_picks(demo)]
    lines += [
        "",
        paragraph(
            f'Pick the top: "{words[picked]}". pick_top always takes the likeliest '
            "word, so the same text always gets the same answer."
        ),
        "",
        paragraph(
            f"Pick at random, a likelier word more often (pick_random, seed "
            f"{demo.seed}, {PICKS} picks):"
        ),
        "  " + "  ".join(chosen),
        "",
        paragraph(
            "The same seed gives the same picks; try --seed 1. Chatbots usually pick "
            "this way, which is why one question can get different answers."
        ),
    ]
    return "\n".join(lines)


def render_repeat(demo: Demo) -> str:
    """Step 8: add the picked word to the text and go again."""
    answer = generate(demo.model, demo.ids)  # picks the top word each time
    words = demo.tokenizer.words
    lines = [
        paragraph(
            "Add the picked word to the text and run the model again, until it picks "
            "<end> or the context window (the most tokens it can hold, here "
            f"{demo.model.config.context}) is full. Here the top word is picked each "
            "time."
        ),
        "",
        "  pass  fed in    picked         cache holds",
    ]
    before = 0
    for number, token in enumerate(answer, start=1):
        fed = token.cached_tokens - before
        before = token.cached_tokens
        feed = counted(fed, "token")
        picked = f"{words[token.token_id]} {token.probability:.1%}"
        cache = f"{counted(token.cached_tokens, 'token')}, {token.cache_bytes:,} bytes"
        lines.append(f"  {number:<6}{feed:<10}{picked:<15}{cache}")

    text = demo.tokenizer.decode(demo.ids + [token.token_id for token in answer])
    lines += ["", paragraph(f"Text now: {text}")]
    if answer[-1].token_id != END_ID:
        lines.append("It stopped because the context window is full.")
    per_token = answer[-1].cache_bytes // answer[-1].cached_tokens
    lines += [
        "",
        paragraph(
            "The KV cache keeps the keys and values (step 3) of every earlier token, "
            "so after the first pass only the newest word is fed in. Without it, every "
            "pass would feed in the whole text again: the same answer, more work. Here "
            f"each token adds {per_token} bytes to the cache."
        ),
    ]
    return "\n".join(lines)


@dataclass(frozen=True)
class Step:
    """One step of the demo."""

    title: str
    code: str
    """The code this step shows, as `file: name`, the file relative to the package."""
    render: Callable[[Demo], str]


STEPS = [
    Step("TOKENS", "model/tokenizer.py: Tokenizer.encode", render_tokens),
    Step("EMBEDDINGS", "model/gpt.py: TinyGPT.forward", render_embeddings),
    Step("QUERY KEY VALUE", "model/gpt.py: Attention.forward", render_query_key_value),
    Step("ATTENTION", "model/gpt.py: Attention.forward", render_attention),
    Step("FEED-FORWARD", "model/gpt.py: FeedForward.forward", render_feed_forward),
    Step("GUESS PER BLOCK", "model/gpt.py: TinyGPT.guess", render_guess_per_block),
    Step("PICK A WORD", "model/generate.py: pick_top", render_pick),
    Step("REPEAT", "model/generate.py: generate", render_repeat),
]


def run(
    demo: Demo,
    pause: Callable[[], None],
    show: Callable[[str], None] = print,
) -> None:
    """Show the steps in order. `pause` is called between steps, not after the last."""
    config = demo.model.config
    parameters = sum(table.numel() for table in demo.model.parameters())
    prompt = demo.tokenizer.decode(demo.ids)
    show(paragraph(f'Prompt: "{prompt}"'))
    show(
        paragraph(
            f"The model reads the prompt and works out the next word in {len(STEPS)} "
            f"steps. It is a GPT with {config.blocks} blocks, {config.heads} heads "
            f"per block and {config.width} numbers per token: {parameters:,} learned "
            "numbers in all, trained on toy sentences about capital cities."
        )
    )
    title_width = max(len(step.title) for step in STEPS) + 2
    rule = "=" * 80
    for number, step in enumerate(STEPS, start=1):
        show(f"\n{rule}")
        show(f"STEP {number}/{len(STEPS)}  {step.title:<{title_width}}{step.code}")
        show(rule)
        body = step.render(demo)
        show("\n".join(line.rstrip() for line in body.splitlines()))
        if number < len(STEPS):
            pause()
