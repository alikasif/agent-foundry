from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_core.runnables import RunnableConfig

from mini_harness.agent.steps import CUT_OFF
from mini_harness.codeact.graph import build_code_agent
from mini_harness.codeact.observation import is_observation
from mini_harness.sandbox.base import CodeResult
from tests.fakes import FakeCodeSession, ScriptedModel, ends_normally, finished_with

CONFIG: RunnableConfig = {"configurable": {"thread_id": "test"}}
NOTHING = CodeResult("", "", None)


def ask(agent, text: str):
    return agent.invoke({"messages": [HumanMessage(text)]}, CONFIG)


def run_block(code: str, why: str = "To see.") -> AIMessage:
    """A reply that asks for one Python block to be run."""
    return ends_normally(f"{why}\n```python run\n{code}\n```")


def observations(state) -> list[str]:
    return [m.text for m in state["messages"] if is_observation(m)]


def test_a_reply_without_a_block_ends_the_turn():
    model = ScriptedModel([ends_normally("hi")])
    session = FakeCodeSession([])
    agent = build_code_agent(model, session, "be brief")

    state = ask(agent, "hello")

    assert state["messages"][-1].content == "hi"
    assert len(model.received) == 1
    assert session.runs == []


def test_the_prompt_is_sent_first_and_not_stored():
    model = ScriptedModel([ends_normally("hi")])
    agent = build_code_agent(model, FakeCodeSession([]), "be brief")

    state = ask(agent, "hello")

    assert model.received[0][0] == SystemMessage("be brief")
    assert not any(isinstance(m, SystemMessage) for m in state["messages"])


def test_a_block_is_run_and_its_output_goes_back_to_the_model():
    model = ScriptedModel([run_block("print(2**10)"), ends_normally("It is 1024.")])
    session = FakeCodeSession([CodeResult("1024\n", "", None)])
    agent = build_code_agent(model, session, "be brief")

    state = ask(agent, "compute")

    assert session.runs == [("python", "print(2**10)")]
    sent_back = model.received[1][-1]
    assert isinstance(sent_back, HumanMessage)
    assert "<stdout>1024\n</stdout>" in sent_back.text
    assert state["messages"][-1].content == "It is 1024."


def test_a_traceback_goes_back_to_the_model():
    traceback = "Traceback (most recent call last):\nZeroDivisionError"
    model = ScriptedModel([run_block("1/0"), ends_normally("Fixed.")])
    session = FakeCodeSession([CodeResult("", "", traceback)])
    agent = build_code_agent(model, session, "be brief")

    ask(agent, "divide")

    assert f"<exception>{traceback}</exception>" in str(model.received[1][-1].content)


def test_several_blocks_in_a_reply_run_in_order_and_come_back_together():
    reply = ends_normally(
        "```python run\na = 1\n```\nThen:\n```python run\nprint(a)\n```"
    )
    model = ScriptedModel([reply, ends_normally("done")])
    session = FakeCodeSession([NOTHING, CodeResult("1\n", "", None)])
    agent = build_code_agent(model, session, "be brief")

    state = ask(agent, "go")

    assert [code for _, code in session.runs] == ["a = 1", "print(a)"]
    [together] = observations(state)
    assert together.count("<execution>") == 2


def test_a_block_with_a_problem_is_not_run_and_the_model_is_told():
    reply = ends_normally("Try:\n```python run\nprint(1)")
    model = ScriptedModel([reply, ends_normally("Sorry.")])
    session = FakeCodeSession([])
    agent = build_code_agent(model, session, "be brief")

    state = ask(agent, "go")

    assert session.runs == []
    [told] = observations(state)
    assert "not closed" in told


def test_a_reply_cut_off_by_the_output_limit_runs_nothing():
    cut_off = AIMessage(
        "Let me:\n```python run\nprint(1)\n```",
        response_metadata=finished_with("length"),
    )
    model = ScriptedModel([cut_off, ends_normally("In pieces then.")])
    session = FakeCodeSession([])
    agent = build_code_agent(model, session, "be brief")

    state = ask(agent, "go")

    assert session.runs == []
    assert CUT_OFF in observations(state)[0]


def test_a_reply_that_ended_unexpectedly_runs_nothing():
    odd = AIMessage(
        "```python run\nprint(1)\n```", response_metadata=finished_with("error")
    )
    model = ScriptedModel([odd, ends_normally("ok")])
    session = FakeCodeSession([])
    agent = build_code_agent(model, session, "be brief")

    state = ask(agent, "go")

    assert session.runs == []
    assert "finish reason: error" in observations(state)[0]


def test_a_cut_off_reply_without_a_block_just_ends_the_turn():
    cut_off = AIMessage("An answer that", response_metadata=finished_with("length"))
    model = ScriptedModel([cut_off])
    agent = build_code_agent(model, FakeCodeSession([]), "be brief")

    state = ask(agent, "go")

    assert state["messages"][-1].content == "An answer that"
    assert len(model.received) == 1


def test_the_step_limit_counts_replies_not_observations():
    model = ScriptedModel([run_block("pass") for _ in range(5)])
    session = FakeCodeSession([NOTHING] * 5)
    agent = build_code_agent(model, session, "be brief", max_steps=3)

    state = ask(agent, "loop")

    assert len(model.received) == 3
    assert len(session.runs) == 3
    assert is_observation(state["messages"][-1])


def test_a_new_question_starts_a_new_count():
    model = ScriptedModel([run_block("pass") for _ in range(4)])
    session = FakeCodeSession([NOTHING] * 4)
    agent = build_code_agent(model, session, "be brief", max_steps=2)

    ask(agent, "first")
    ask(agent, "second")

    assert len(model.received) == 4
