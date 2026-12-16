from langchain_core.messages import AIMessage, HumanMessage

from mini_harness.codeact.observation import is_observation, observation
from mini_harness.sandbox.base import CodeResult


def test_a_result_is_shown_with_its_three_parts():
    message = observation([CodeResult("out\n", "warn\n", "Boom")])

    assert message.content == (
        "<execution>\n"
        "<stdout>out\n</stdout>\n"
        "<stderr>warn\n</stderr>\n"
        "<exception>Boom</exception>\n"
        "</execution>"
    )


def test_a_missing_exception_is_shown_empty():
    message = observation([CodeResult("1\n", "", None)])

    assert "<exception></exception>" in message.text


def test_each_result_has_its_own_execution_in_order():
    message = observation(
        [CodeResult("first", "", None), CodeResult("second", "", None)]
    )

    assert message.text.count("<execution>") == 2
    assert message.text.index("first") < message.text.index("second")


def test_lone_surrogates_in_the_output_are_replaced():
    message = observation([CodeResult("a\ud800b", "", "bad \udc00 text")])

    assert "a\ufffdb" in message.text
    assert "bad \ufffd text" in message.text
    message.text.encode("utf-8")


def test_an_observation_is_recognised_and_other_messages_are_not():
    assert is_observation(observation([CodeResult("", "", None)]))
    assert not is_observation(HumanMessage("a question"))
    assert not is_observation(AIMessage("an answer"))
