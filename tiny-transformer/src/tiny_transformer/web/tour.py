"""The guided tour: eight steps of text for the page, and the facts about the Poland
prompt that go with them.

The captions say the same as the terminal demo's steps (`walkthrough/steps.py`), and
like them they stay true for any prompt. Anything about the Poland prompt is a
`PolandNote`: the page shows it only for that prompt, and only while the switches
match `requires`. `tests/web/test_tour.py` checks every note against the model.

Blocks and heads are numbered from 1 here, as in the API.
"""

from dataclasses import asdict, dataclass

Switch = dict[str, list | float]
"""Switch settings in the API's shape.

Like `{"heads_off": [[block, head]], "blocks_off": [block]}`. A note's `requires` may
also hold `"temperature"`, when its numbers are read from the final guesses, which
the temperature changes.
"""


def all_on() -> Switch:
    """A fresh "nothing switched off" setting, so notes never share one dict."""
    return {"heads_off": [], "blocks_off": []}


@dataclass(frozen=True)
class PolandNote:
    """A fact about the Poland prompt, true while the switches match `requires`."""

    text: str
    requires: Switch


@dataclass(frozen=True)
class TourStep:
    """One stop of the tour."""

    id: str
    view: str
    """Which view of the page the step shows."""
    block: int | None
    """The block the step looks at, counted from 1, or None for a step about all."""
    title: str
    caption: str
    notes: tuple[PolandNote, ...] = ()
    action: Switch | None = None
    """The switches that the step's "Try it" button sets."""


TOUR = [
    TourStep(
        id="tokens",
        view="tokens",
        block=None,
        title="Words become ids",
        caption=(
            "The model cannot read letters. It reads ids: one whole number for every "
            "word it knows. A word turned into an id is called a token. Id 0 is "
            "<end>, a made-up word that marks the end of a sentence."
        ),
    ),
    TourStep(
        id="embeddings",
        view="embeddings",
        block=None,
        title="Each token becomes a row of numbers",
        caption=(
            "Each token gets two rows of numbers: a word row, which says which word "
            "it is, and a place row, which says where it sits. The model adds the "
            "two, number by number. The sum is the token's embedding, the row that "
            "goes into the first block. Nobody chose these numbers: they started "
            "random, and training moved the ones it used."
        ),
    ),
    TourStep(
        id="qkv",
        view="qkv",
        block=1,
        title="Query, key and value",
        caption=(
            "Each token makes three new rows from its own row: a query (what it is "
            "looking for), a key (what it offers) and a value (what it hands over if "
            "chosen). A head is one small attention unit, and each block has "
            "several. Every token gets its own key and value; the next step "
            "compares a query with every key."
        ),
    ),
    TourStep(
        id="attention",
        view="attention",
        block=2,
        title="Attention: who looks at whom",
        caption=(
            "A query that matches a key means a bigger share of attention. Each head "
            "decides how much every token looks at each token. In a head's grid each "
            "row is one token looking back, and the shares in a row add up to 100%. "
            "A token may look at itself and at earlier tokens, never at later ones. "
            "Each head then takes a blend of the value rows, weighted by these "
            "shares, and the blends are added to the token's row. Added, not "
            "swapped in: what the row already held stays."
        ),
        notes=(
            PolandNote(
                text=(
                    "From the last word, 'is' (bottom row), block 2 head 1 puts almost "
                    "all of its attention on 'poland'."
                ),
                requires=all_on(),
            ),
            PolandNote(
                text="With block 2, head 1 off, warsaw falls from 65.8% to 0.4%.",
                requires={"heads_off": [[2, 1]], "blocks_off": [], "temperature": 1.0},
            ),
        ),
        action={"heads_off": [[2, 1]], "blocks_off": []},
    ),
    TourStep(
        id="feed_forward",
        view="feed_forward",
        block=2,
        title="Feed-forward: recall",
        caption=(
            "Each token, on its own, is matched against many learned patterns. The "
            "patterns that match recall an answer, and the answer is added to the "
            "token's row. The two guess lists show the selected word's top guesses "
            "before and after this step. They are a peek, not a real output: the "
            "half-finished row is read the way the final readout would read it. "
            "The model gives one real answer, at the very end."
        ),
        notes=(
            PolandNote(
                text="warsaw is 3.8% before block 2's feed-forward and 65.8% after it.",
                requires=all_on(),
            ),
        ),
    ),
    TourStep(
        id="guesses",
        view="guesses",
        block=None,
        title="The guess forms, block by block",
        caption=(
            "Watch the guess form. After each block the row is read out again. Only "
            "the last readout is the model's real output; the earlier ones show what "
            "the model would say if it stopped there."
        ),
    ),
    TourStep(
        id="pick",
        view="pick",
        block=None,
        title="Scores become a pick",
        caption=(
            "The model ends with one score for each word it knows. Every score is "
            "made positive and divided by the total, so that all the probabilities "
            "add up to 100%. This is called softmax. Then a word is picked: the "
            "likeliest one every time, or a random one, a likelier word more often. "
            "A lower temperature favours the likeliest words; a higher one spreads "
            "the picks out."
        ),
    ),
    TourStep(
        id="generate",
        view="generate",
        block=None,
        title="Add the word and go again",
        caption=(
            "The picked word is added to the text and the model runs again, until it "
            "picks <end> or the context window (the most tokens it can hold) is "
            "full. The KV cache keeps the keys and values of every earlier token, so "
            "after the first pass only the newest word is fed in: the same answer, "
            "less work."
        ),
    ),
]


def tour_json() -> list[dict]:
    """The tour as plain dicts, for the page."""
    steps = []
    for step in TOUR:
        entry: dict = asdict(step)
        entry["notes"] = list(entry["notes"])  # a list, as JSON will show it
        steps.append(entry)
    return steps
