import pytest

from tiny_transformer.model.tokenizer import END, PromptError, Tokenizer

WORDS = ["the", "capital", "of", "is", "poland", "france", "warsaw", "paris"]


def make_tokenizer() -> Tokenizer:
    return Tokenizer(WORDS)


def test_end_is_id_zero_then_sorted_words():
    tokenizer = make_tokenizer()
    assert tokenizer.words == [END] + sorted(WORDS)


def test_round_trip():
    tokenizer = make_tokenizer()
    text = "the capital of poland is"
    assert tokenizer.decode(tokenizer.encode(text)) == text


def test_upper_case_is_accepted():
    tokenizer = make_tokenizer()
    assert tokenizer.encode("The Poland") == tokenizer.encode("the poland")


def test_unknown_word_lists_vocabulary():
    tokenizer = make_tokenizer()
    with pytest.raises(PromptError) as error:
        tokenizer.encode("the capital of germany is")
    assert "germany" in str(error.value)
    assert "poland" in str(error.value)


def test_empty_prompt():
    tokenizer = make_tokenizer()
    with pytest.raises(PromptError):
        tokenizer.encode("  ")


def test_too_long_prompt():
    tokenizer = make_tokenizer()
    with pytest.raises(PromptError) as error:
        tokenizer.encode(" ".join(["the"] * 16), limit=15)
    assert "15" in str(error.value)
    assert len(tokenizer.encode(" ".join(["the"] * 15), limit=15)) == 15


def test_unknown_words_listed():
    tokenizer = make_tokenizer()
    with pytest.raises(PromptError) as error:
        tokenizer.encode("the capital of mars is")
    assert error.value.unknown == ["mars"]


def test_other_prompt_errors_have_no_unknown():
    tokenizer = make_tokenizer()
    with pytest.raises(PromptError) as error:
        tokenizer.encode("")
    assert error.value.unknown == []
    assert PromptError("plain").unknown == []
