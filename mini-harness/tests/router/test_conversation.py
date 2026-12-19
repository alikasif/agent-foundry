from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from langchain_core.tools import tool
from langgraph.graph.state import CompiledStateGraph

from mini_harness.agent.graph import build_agent
from mini_harness.codeact.graph import build_code_agent
from mini_harness.router.choose import Exchange, Mode
from mini_harness.router.conversation import Conversation
from mini_harness.sandbox.base import CodeResult
from tests.fakes import (
    FakeCodeSession,
    FakeProgress,
    FakeSave,
    FakeSearch,
    ScriptedModel,
    call_tools,
    ends_normally,
)


@tool
def echo(text: str) -> str:
    """Return the text."""
    return text


def react_loop(model: ScriptedModel, max_steps: int = 30):
    return build_agent(model, [echo], "react prompt", FakeSave(), max_steps)


def code_loop(
    model: ScriptedModel, session: FakeCodeSession | None = None, max_steps: int = 30
):
    session = session or FakeCodeSession([])
    return build_code_agent(
        model,
        session,
        FakeSearch(),
        FakeProgress(),
        "code prompt",
        FakeSave(),
        max_steps,
    )


def turn(conversation: Conversation, mode: Mode, question: str) -> None:
    """What run_turn does, without the printing."""
    conversation.agents[mode].invoke(
        {"messages": [HumanMessage(question)]}, conversation.config
    )
    conversation.finish(mode, question)


def words(messages: list[BaseMessage]) -> list[tuple[str, str]]:
    """(type, text) of what a model was sent, without the system prompt."""
    return [(message.type, message.text) for message in messages[1:]]


def test_with_no_router_the_only_loop_is_chosen():
    conversation = Conversation({"codeact": code_loop(ScriptedModel([]))})

    choice = conversation.pick("anything")

    assert choice.mode == "codeact"
    assert choice.usage is None
    assert not conversation.routes


def test_a_router_decides_even_with_one_loop():
    router = ScriptedModel(["tools"])
    conversation = Conversation({"react": react_loop(ScriptedModel([]))}, router)

    conversation.pick("anything")

    assert conversation.routes
    assert len(router.received) == 1


def test_with_two_loops_the_router_chooses_and_its_usage_is_kept():
    usage = {"input_tokens": 9, "output_tokens": 1, "total_tokens": 10}
    router = ScriptedModel([AIMessage("code", usage_metadata=usage)])
    loops: dict[Mode, CompiledStateGraph] = {
        "react": react_loop(ScriptedModel([])),
        "codeact": code_loop(ScriptedModel([])),
    }
    conversation = Conversation(loops, router)

    choice = conversation.pick("sum these")

    assert conversation.routes
    assert choice.mode == "codeact"
    assert choice.usage == usage


def test_the_router_is_shown_the_last_question_and_answer():
    router = ScriptedModel(["tools", "tools"])
    loops: dict[Mode, CompiledStateGraph] = {
        "react": react_loop(ScriptedModel(["It is 4."])),
        "codeact": code_loop(ScriptedModel([])),
    }
    conversation = Conversation(loops, router)

    conversation.pick("first")
    turn(conversation, "react", "what is 2+2?")
    conversation.pick("again")

    assert "Last question" not in router.received[0][1].text
    assert router.received[1][1].text == (
        "Last question: what is 2+2?\nLast answer: It is 4.\n\nTask: again"
    )


def test_the_code_loop_sees_the_react_question_and_answer_but_no_tool_calls():
    react = ScriptedModel([call_tools(("echo", {"text": "tool text"})), "The answer."])
    code = ScriptedModel([ends_normally("Next answer.")])
    conversation = Conversation(
        {"react": react_loop(react), "codeact": code_loop(code)}, ScriptedModel([])
    )

    turn(conversation, "react", "use the tool")
    turn(conversation, "codeact", "and now?")

    assert words(code.received[0]) == [
        ("human", "use the tool"),
        ("ai", "The answer."),
        ("human", "and now?"),
    ]


def test_the_react_loop_sees_the_code_question_and_answer_but_no_code_or_results():
    block = "Computing.\n```python run\nprint(6 * 7)\n```"
    code = ScriptedModel([ends_normally(block), ends_normally("It is 42.")])
    session = FakeCodeSession([CodeResult("42\n", "", None, None)])
    react = ScriptedModel(["Fine."])
    conversation = Conversation(
        {"react": react_loop(react), "codeact": code_loop(code, session)},
        ScriptedModel([]),
    )

    turn(conversation, "codeact", "what is 6*7?")
    turn(conversation, "react", "thanks")

    assert session.runs == [("python", "print(6 * 7)")]
    assert words(react.received[0]) == [
        ("human", "what is 6*7?"),
        ("ai", "It is 42."),
        ("human", "thanks"),
    ]


def test_both_loops_keep_what_they_were_told_over_several_turns():
    react = ScriptedModel(["r1", "r2"])
    code = ScriptedModel([ends_normally("c1"), ends_normally("c2")])
    conversation = Conversation(
        {"react": react_loop(react), "codeact": code_loop(code)}, ScriptedModel([])
    )

    turn(conversation, "react", "q1")
    turn(conversation, "codeact", "q2")
    turn(conversation, "react", "q3")
    turn(conversation, "codeact", "q4")

    assert words(react.received[1]) == [
        ("human", "q1"),
        ("ai", "r1"),
        ("human", "q2"),
        ("ai", "c1"),
        ("human", "q3"),
    ]
    assert [text for _, text in words(code.received[1])] == [
        "q1",
        "r1",
        "q2",
        "c1",
        "q3",
        "r2",
        "q4",
    ]


def test_a_turn_stopped_at_the_step_limit_leaves_the_other_loop_an_answer():
    endless = ScriptedModel([call_tools(("echo", {"text": "again"})) for _ in range(5)])
    code = ScriptedModel([ends_normally("ok")])
    conversation = Conversation(
        {"react": react_loop(endless, max_steps=2), "codeact": code_loop(code)},
        ScriptedModel([]),
    )

    turn(conversation, "react", "loop forever")
    turn(conversation, "codeact", "never mind")

    assert words(code.received[0]) == [
        ("human", "loop forever"),
        ("ai", "(stopped at the step limit, no answer)"),
        ("human", "never mind"),
    ]


def test_an_empty_answer_is_copied_as_no_reply():
    react = ScriptedModel(["  "])
    code = ScriptedModel([ends_normally("ok")])
    conversation = Conversation(
        {"react": react_loop(react), "codeact": code_loop(code)}, ScriptedModel([])
    )

    turn(conversation, "react", "say nothing")
    turn(conversation, "codeact", "next")

    assert ("ai", "(no reply)") in words(code.received[0])


def test_an_answer_with_a_run_block_is_not_run_by_the_other_loop():
    answer = "Write it like this:\n```python run\nprint('hi')\n```"
    session = FakeCodeSession([])
    code = ScriptedModel([ends_normally("ok")])
    conversation = Conversation(
        {
            "react": react_loop(ScriptedModel([answer])),
            "codeact": code_loop(code, session),
        },
        ScriptedModel([]),
    )

    turn(conversation, "react", "how do I print?")
    turn(conversation, "codeact", "thanks")

    assert session.runs == []
    assert len(code.received) == 1


def test_a_code_turn_stopped_at_the_step_limit_leaves_react_an_answer():
    code = ScriptedModel([ends_normally("Again.\n```python run\npass\n```")] * 3)
    session = FakeCodeSession([CodeResult("", "", None, None)] * 3)
    react = ScriptedModel(["ok"])
    conversation = Conversation(
        {"react": react_loop(react), "codeact": code_loop(code, session, max_steps=2)},
        ScriptedModel([]),
    )

    turn(conversation, "codeact", "loop forever")
    turn(conversation, "react", "never mind")

    assert words(react.received[0]) == [
        ("human", "loop forever"),
        ("ai", "(stopped at the step limit, no answer)"),
        ("human", "never mind"),
    ]


def test_a_final_answer_of_the_code_loop_is_copied_to_react():
    block = "Done.\n```python run\nprint('table')\nFINAL('the answer')\n```"
    code = ScriptedModel([ends_normally(block)])
    session = FakeCodeSession([CodeResult("table\n", "", None, "the answer")])
    react = ScriptedModel(["ok"])
    conversation = Conversation(
        {"react": react_loop(react), "codeact": code_loop(code, session)},
        ScriptedModel([]),
    )

    turn(conversation, "codeact", "what is it?")
    turn(conversation, "react", "thanks")

    assert words(react.received[0]) == [
        ("human", "what is it?"),
        ("ai", "table\nthe answer"),
        ("human", "thanks"),
    ]


def test_there_is_no_last_exchange_before_the_first_turn():
    conversation = Conversation({"react": react_loop(ScriptedModel([]))})

    assert conversation.last is None


def test_the_last_exchange_is_the_question_and_answer_of_the_turn_before():
    react = ScriptedModel(["r1", "r2"])
    conversation = Conversation({"react": react_loop(react)})

    turn(conversation, "react", "q1")
    assert conversation.last == Exchange("q1", "r1")
    turn(conversation, "react", "q2")

    assert conversation.last == Exchange("q2", "r2")


def test_the_answer_of_a_loop_is_its_last_reply_before_the_turn_is_finished():
    code = ScriptedModel([ends_normally("  Done.  \n")])
    conversation = Conversation({"codeact": code_loop(code)})

    conversation.agents["codeact"].invoke(
        {"messages": [HumanMessage("go")]}, conversation.config
    )

    assert conversation.answer("codeact") == "Done."
    assert conversation.last is None


def test_a_blank_reply_is_an_answer_that_is_empty():
    conversation = Conversation({"react": react_loop(ScriptedModel(["  "]))})

    conversation.agents["react"].invoke(
        {"messages": [HumanMessage("go")]}, conversation.config
    )

    assert conversation.answer("react") == ""


def test_a_loop_stopped_at_the_step_limit_has_no_answer():
    endless = ScriptedModel([call_tools(("echo", {"text": "again"})) for _ in range(5)])
    conversation = Conversation({"react": react_loop(endless, max_steps=2)})

    conversation.agents["react"].invoke(
        {"messages": [HumanMessage("loop forever")]}, conversation.config
    )

    assert conversation.answer("react") is None


def test_a_code_loop_stopped_at_the_step_limit_has_no_answer():
    code = ScriptedModel([ends_normally("Again.\n```python run\npass\n```")] * 3)
    session = FakeCodeSession([CodeResult("", "", None, None)] * 3)
    conversation = Conversation({"codeact": code_loop(code, session, max_steps=2)})

    conversation.agents["codeact"].invoke(
        {"messages": [HumanMessage("loop forever")]}, conversation.config
    )

    assert conversation.answer("codeact") is None
