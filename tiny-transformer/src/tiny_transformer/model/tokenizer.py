"""Words to ids and back. The model only ever sees the ids."""

END = "<end>"
"""A pseudo-word that marks the end of a sentence. It is always id 0."""


class PromptError(ValueError):
    """The prompt cannot be fed to the model. The message says why."""


class Tokenizer:
    """One id per word. The ids are positions in an alphabetical word list."""

    def __init__(self, words: list[str]) -> None:
        unique_words = sorted(set(words) - {END})
        self.words = [END] + unique_words
        # END is not a word a user can type, so it is left out of the lookup.
        self.ids = {
            word: number for number, word in enumerate(self.words) if word != END
        }

    def encode(self, text: str, limit: int | None = None) -> list[int]:
        """Turn a prompt into ids. Raises PromptError if it cannot be used."""
        words = text.lower().split()
        if len(words) == 0:
            raise PromptError("The prompt is empty. Type at least one word.")
        if limit is not None and len(words) > limit:
            raise PromptError(
                f"The prompt has {len(words)} words, but at most {limit} fit."
            )
        unknown = [word for word in words if word not in self.ids]
        if len(unknown) > 0:
            known = ", ".join(self.words[1:])
            raise PromptError(
                f"Not in the vocabulary: {', '.join(unknown)}. Known words: {known}"
            )
        return [self.ids[word] for word in words]

    def decode(self, ids: list[int]) -> str:
        """Turn ids back into words."""
        return " ".join(self.words[number] for number in ids)
