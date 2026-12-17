import re

from langchain_core.messages import AIMessage, HumanMessage

from mini_harness.codeact.observation import (
    STOP_SEQUENCE,
    is_observation,
    observation,
)
from mini_harness.sandbox.base import CodeResult
from tests.fakes import FakeSave


def test_a_result_is_shown_with_its_three_parts():
    message = observation([CodeResult("out\n", "warn\n", "Boom", None)], FakeSave())

    assert message.content == (
        "<execution>\n"
        "<stdout>out\n</stdout>\n"
        "<stderr>warn\n</stderr>\n"
        "<exception>Boom</exception>\n"
        "</execution>"
    )


def test_a_missing_exception_is_shown_empty():
    message = observation([CodeResult("1\n", "", None, None)], FakeSave())

    assert "<exception></exception>" in message.text


def test_each_result_has_its_own_execution_in_order():
    message = observation(
        [CodeResult("first", "", None, None), CodeResult("second", "", None, None)],
        FakeSave(),
    )

    assert message.text.count("<execution>") == 2
    assert message.text.index("first") < message.text.index("second")


def test_lone_surrogates_in_the_output_are_replaced():
    message = observation(
        [CodeResult("a\ud800b", "", "bad \udc00 text", None)], FakeSave()
    )

    assert "a\ufffdb" in message.text
    assert "bad \ufffd text" in message.text
    message.text.encode("utf-8")


def test_an_observation_is_recognised_and_other_messages_are_not():
    assert is_observation(observation([CodeResult("", "", None, None)], FakeSave()))
    assert not is_observation(HumanMessage("a question"))
    assert not is_observation(AIMessage("an answer"))


def test_each_part_is_capped_on_its_own_keeping_head_and_tail():
    big = "H" + "a" * 10_000 + "T"
    results = {
        "stdout": CodeResult(big, "", None, None),
        "stderr": CodeResult("", big, None, None),
        "exception": CodeResult("", "", big, None),
    }

    for part, result in results.items():
        text = observation([result], FakeSave()).text

        assert f"<{part}>H" in text
        assert f"T</{part}>" in text
        assert "characters cut" in text
        assert len(text) < 4_500


def test_a_long_part_does_not_cut_the_short_ones():
    result = CodeResult("x" * 10_000, "a warning\n", "Boom", None)

    text = observation([result], FakeSave()).text

    assert "<stderr>a warning\n</stderr>" in text
    assert "<exception>Boom</exception>" in text


def test_a_part_at_the_limit_is_not_cut():
    text = observation([CodeResult("x" * 4_000, "", None, None)], FakeSave()).text

    assert "characters cut" not in text


def test_the_stop_sequence_is_a_new_line_and_the_start_of_every_result():
    text = observation([CodeResult("", "", None, None)], FakeSave()).text

    assert STOP_SEQUENCE.startswith("\n")
    assert text.startswith(STOP_SEQUENCE[1:])


# --- long parts are saved ---


def test_each_long_part_is_saved_whole_on_its_own_and_named_in_its_own_tag():
    save = FakeSave()
    stdout, stderr, exception = ("O" * 9_000, "E" * 8_000, "X" * 7_000)

    text = observation([CodeResult(stdout, stderr, exception, None)], save).text

    assert save.texts == [stdout, stderr, exception]
    for part, number in (("stdout", 1), ("stderr", 2), ("exception", 3)):
        tag = re.search(f"<{part}>(.*)</{part}>", text, re.DOTALL)
        assert tag
        assert f"the full text is in saved/{number}.txt" in tag.group(1)


def test_a_part_that_fits_is_not_saved_and_the_others_still_are():
    save = FakeSave()

    text = observation(
        [CodeResult("x" * 5_000, "a warning\n", "Boom", None)], save
    ).text

    assert save.texts == ["x" * 5_000]
    assert "<stderr>a warning\n</stderr>" in text
    assert "<exception>Boom</exception>" in text


def test_every_result_saves_its_own_long_parts():
    save = FakeSave()
    results = [
        CodeResult("A" * 5_000, "", None, None),
        CodeResult("B" * 5_000, "", None, None),
    ]

    text = observation(results, save).text

    assert save.texts == ["A" * 5_000, "B" * 5_000]
    assert text.index("saved/1.txt") < text.index("saved/2.txt")


def test_when_saving_fails_the_part_is_cut_as_before_without_a_path():
    big = "H" + "a" * 10_000 + "T"

    text = observation([CodeResult(big, "", None, None)], FakeSave(OSError())).text

    assert "<stdout>H" in text
    assert "T</stdout>" in text
    assert "6,002 characters cut] ..." in text
    assert "the full text is in" not in text


def test_the_saved_text_is_the_cleaned_text_the_model_is_shown():
    save = FakeSave()

    observation([CodeResult("a\ud800b" + "x" * 5_000, "", None, None)], save)

    assert save.texts == ["a\ufffdb" + "x" * 5_000]
    save.texts[0].encode("utf-8")
