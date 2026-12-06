"""``web_search`` in the chat session: its budget, per message, and when it exists."""

import asyncio

import pytest
from google.adk.tools.base_tool import BaseTool
from google.adk.tools.function_tool import FunctionTool

from harness.agent.build import build_agent
from harness.agent.session import ChatSession, Step, _web_search
from harness.search.model import Hit
from harness.tools.plan.tool import PlanState, make_plan
from harness.tools.search.tool import SearchBudget, make_web_search
from tests.fakes import ScriptedLlm, call, reply, text


def search(query: str) -> list[Hit]:
    return [Hit("t", "https://a.com", "c", 0.5)]


async def steps(chat: ChatSession, message: str) -> list[Step]:
    return [step async for step in chat.send(message)]


def search_results(found: list[Step]) -> list[dict]:
    return [s.data for s in found if s.kind == "tool_result" and s.name == "web_search"]


def ask(number: int):
    return reply(call("web_search", f"w{number}", queries=["q"]))


def test_the_budget_starts_again_with_each_message() -> None:
    state = PlanState()
    budget = SearchBudget()
    tools: list[BaseTool] = [
        FunctionTool(make_plan(state)),
        FunctionTool(make_web_search(search, budget)),
    ]
    llm = ScriptedLlm(
        script=[
            *(ask(n) for n in (1, 2, 3, 4)),
            reply(text("first done")),
            ask(5),
            reply(text("second done")),
        ]
    )
    chat = ChatSession(
        build_agent(llm, tools, "be useful", state), state, search_budget=budget
    )

    first = search_results(asyncio.run(steps(chat, "one")))
    second = search_results(asyncio.run(steps(chat, "two")))

    assert ["error" in r for r in first] == [False, False, False, True]
    assert "limit" in first[3]["error"]
    assert ["error" in r for r in second] == [False]
    assert budget.used == 1


def test_a_chat_without_a_budget_still_sends() -> None:
    state = PlanState()
    llm = ScriptedLlm(script=[reply(text("hi"))])
    chat = ChatSession(build_agent(llm, [], "be useful", state), state)

    found = asyncio.run(steps(chat, "hello"))

    assert [s.kind for s in found] == ["text"]


@pytest.mark.parametrize(
    ("has_search", "network", "exists"),
    [
        (True, True, True),
        (True, False, False),
        (False, True, False),
        (False, False, False),
    ],
)
def test_the_tool_exists_only_with_a_search_function_and_a_network(
    has_search: bool, network: bool, exists: bool
) -> None:
    tool = _web_search(search if has_search else None, network, SearchBudget())

    assert (tool is not None) is exists
