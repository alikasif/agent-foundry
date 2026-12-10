"""The training text: 72 short sentences about the capitals of eight countries.

The model learns from these sentences and nothing else. Each country has nine.
Five of them start with "the capital of X is", and those five end in the capital
three times, in `old` once and in `big` once. So after "the capital of poland is"
the data says `warsaw` three times out of five, and a model that has really learned
the data says `warsaw` with a probability of about 0.6.

The longest sentence has 6 words, so the model only ever sees the first six places.
"""

from tiny_transformer.model.tokenizer import Tokenizer

CAPITALS = {
    "poland": "warsaw",
    "france": "paris",
    "italy": "rome",
    "spain": "madrid",
    "japan": "tokyo",
    "egypt": "cairo",
    "india": "delhi",
    "peru": "lima",
}


def sentences() -> list[str]:
    """All 72 sentences, nine for each country."""
    texts: list[str] = []
    for country, capital in CAPITALS.items():
        # The main sentence appears three times, so it carries 3 of the 5 votes.
        for _ in range(3):
            texts.append(f"the capital of {country} is {capital}")
        texts.append(f"the capital of {country} is old")
        texts.append(f"the capital of {country} is big")
        # The same fact in other words.
        texts.append(f"{capital} is the capital of {country}")
        texts.append(f"in {country} the capital is {capital}")
        texts.append(f"{country} has a capital called {capital}")
        texts.append(f"people in {country} visit {capital}")
    return texts


def make_tokenizer() -> Tokenizer:
    """A tokenizer that knows every word in the sentences."""
    words: list[str] = []
    for text in sentences():
        words.extend(text.split())
    return Tokenizer(words)
