import pytest

from mini_harness.agent.text import clean_text


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("\ud800", "\ufffd"),
        ("\ud800abc", "\ufffdabc"),
        ("ab\udc00cd", "ab\ufffdcd"),
        ("abc\ud83d", "abc\ufffd"),
        ("\ud800\ud800", "\ufffd\ufffd"),
        ("\U0001f600\ud800", "\U0001f600\ufffd"),
    ],
)
def test_each_lone_surrogate_becomes_one_replacement_character(text, expected):
    assert clean_text(text) == expected


def test_a_valid_emoji_is_unchanged():
    assert clean_text("hi \U0001f600 there") == "hi \U0001f600 there"


def test_a_pair_split_into_two_surrogates_is_joined():
    assert clean_text("\ud83d\ude00") == "\U0001f600"


def test_ordinary_text_is_unchanged():
    assert clean_text("plain ünïcode 日本語") == "plain ünïcode 日本語"
