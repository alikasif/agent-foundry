"""How the agent is put together."""

from typing import Any

from google.adk.tools.function_tool import FunctionTool

from harness.agent.build import build_agent
from harness.tools.plan.tool import PlanState, make_plan
from tests.fakes import ScriptedLlm


def test_build_agent() -> None:
    state = PlanState()
    llm = ScriptedLlm()
    tool = FunctionTool(make_plan(state))

    agent = build_agent(llm, [tool], "do {x}", state)

    assert agent.model is llm
    assert agent.tools == [tool]
    assert callable(agent.instruction)  # a callable is not templated
    assert not agent.sub_agents


def test_the_gate_follows_the_plan_state() -> None:
    state = PlanState()
    agent = build_agent(ScriptedLlm(), [], "x", state)
    gate: Any = agent.before_tool_callback

    async def bash(command: str) -> dict:
        return {}

    asked = {"tool": FunctionTool(bash), "args": {}, "tool_context": None}

    assert "error" in gate(**asked)
    state.record("u", ["s"], 0)
    assert gate(**asked) is None


def instruction(agent: Any) -> str:
    return agent.instruction(None)


def test_no_plan_adds_nothing_to_the_instruction() -> None:
    state = PlanState()
    agent = build_agent(ScriptedLlm(), [], "do {x}", state)

    assert instruction(agent) == "do {x}"


def test_an_unfinished_plan_is_added_at_each_call() -> None:
    state = PlanState()
    agent = build_agent(ScriptedLlm(), [], "do {x}", state)

    state.record("fix {the} bug", ["read", "fix"], 1)
    text = instruction(agent)

    assert text.startswith("do {x}")
    assert "Current plan (from earlier messages)" in text
    assert "fix {the} bug" in text
    assert "1. [x] read\n2. [ ] fix" in text

    state.record("fix {the} bug", ["read", "fix"], 2)
    assert instruction(agent) == "do {x}"

    state.record("other", ["a"], 0)
    assert "other" in instruction(agent)
    state.clear()
    assert instruction(agent) == "do {x}"


def test_a_new_message_keeps_the_plan_in_the_instruction() -> None:
    state = PlanState()
    agent = build_agent(ScriptedLlm(), [], "x", state)
    state.record("u", ["a"], 0)

    state.reset()

    assert "1. [ ] a" in instruction(agent)
