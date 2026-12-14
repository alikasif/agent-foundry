from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.runnables import RunnableConfig

from mini_harness.agent.graph import build_agent
from tests.fakes import ScriptedModel

CONFIG: RunnableConfig = {"configurable": {"thread_id": "test"}}


def ask(agent, text: str):
    return agent.invoke({"messages": [HumanMessage(text)]}, CONFIG)


def test_direct_answer_ends_turn():
    model = ScriptedModel(["hi"])
    agent = build_agent(model, "be brief")

    state = ask(agent, "hello")

    assert state["messages"][-1].content == "hi"
    assert len(model.received) == 1


def test_system_prompt_is_sent_first_and_not_stored():
    model = ScriptedModel(["hi"])
    agent = build_agent(model, "be brief")

    state = ask(agent, "hello")

    assert model.received[0][0] == SystemMessage("be brief")
    assert not any(isinstance(m, SystemMessage) for m in state["messages"])


def test_memory_across_turns():
    model = ScriptedModel(["first answer", "second answer"])
    agent = build_agent(model, "be brief")

    ask(agent, "first question")
    ask(agent, "second question")

    second_input = [m.content for m in model.received[1]]
    assert "first question" in second_input
    assert "first answer" in second_input
    assert "second question" in second_input
