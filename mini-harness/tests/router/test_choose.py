import pytest
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage

from mini_harness.router.choose import Choice, Exchange, choose_mode
from tests.fakes import ScriptedModel


def ask_router(
    reply: str | AIMessage, question: str = "go", last: Exchange | None = None
) -> tuple[Choice, ScriptedModel]:
    model = ScriptedModel([reply])
    return choose_mode(model, question, last), model


@pytest.mark.parametrize("reply", ["code", "Code", "  CODE\n", "code "])
def test_code_chooses_codeact_however_it_is_written(reply: str):
    choice, _ = ask_router(reply)

    assert choice.mode == "codeact"


@pytest.mark.parametrize(
    "reply", ["tools", "Tools", "", "I think code would be best", "coding", "code."]
)
def test_anything_else_chooses_react(reply: str):
    choice, _ = ask_router(reply)

    assert choice.mode == "react"


def test_the_usage_of_the_routing_call_is_passed_on():
    usage = {"input_tokens": 12, "output_tokens": 1, "total_tokens": 13}

    choice, _ = ask_router(AIMessage("code", usage_metadata=usage))

    assert choice.usage == usage


def test_the_model_gets_the_prompt_and_the_task():
    _, model = ask_router("tools", "list the files")

    system, human = model.received[0]
    assert isinstance(system, SystemMessage)
    assert "Reply with one word, tools or code." in system.text
    assert human == HumanMessage("Task: list the files")


def test_the_last_question_and_answer_are_sent_before_the_task():
    last = Exchange("how many files?", "There are 3.")

    _, model = ask_router("tools", "list them", last)

    assert model.received[0][1].text == (
        "Last question: how many files?\nLast answer: There are 3.\n\nTask: list them"
    )


def test_a_long_last_question_and_answer_are_each_cut_to_1000_characters():
    last = Exchange("q" * 5_000, "a" * 5_000)

    _, model = ask_router("tools", "next", last)

    text = model.received[0][1].text
    assert len(text) < 2_300
    assert "characters cut" in text
    assert text.startswith("Last question: qqq")
    assert text.endswith("Task: next")


def test_an_error_from_the_model_is_not_caught():
    class Failing:
        def invoke(self, messages, /):
            raise ConnectionError("no network")

    with pytest.raises(ConnectionError):
        choose_mode(Failing(), "go", None)
