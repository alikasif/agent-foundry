def clean_text(text: str) -> str:
    """Replace each lone surrogate with U+FFFD, so the text is valid UTF-8.

    Going through UTF-16 pairs up a split emoji and flags exactly one character
    per lone surrogate. A UTF-8 round trip would flag several.
    """
    return text.encode("utf-16-le", "surrogatepass").decode("utf-16-le", "replace")
