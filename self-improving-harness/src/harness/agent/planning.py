"""The look before a goal: an agent in a sandbox that cannot change the copy."""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path

from google.adk.models.base_llm import BaseLlm

from harness.agent.build import build_agent
from harness.agent.session import ChatSession, stop_sandbox
from harness.memory.store import MemoryStore
from harness.prompts.load import load_planner_prompt, load_tool_descriptions
from harness.sandbox.channel import finish
from harness.sandbox.container import Container, ContainerSpec, ensure_image
from harness.sandbox.interpreter import Interpreter
from harness.search.model import SearchFn
from harness.tools.memory.tool import make_memory_tools
from harness.tools.plan.tool import PlanState
from harness.tools.propose.tool import ProposalState, make_propose
from harness.tools.registry import build_look_tools
from harness.tools.search.tool import SearchBudget, make_web_search
from harness.workspace.snapshot import SessionCopy

LOOK_CALLS = 15


@dataclass(frozen=True)
class LookSession:
    session: ChatSession
    proposals: ProposalState


@asynccontextmanager
async def open_look(
    llm: BaseLlm,
    copy: SessionCopy,
    *,
    network: bool,
    image_dir: Path,
    search: SearchFn | None = None,
    memory: MemoryStore | None = None,
    project: str | None = None,
) -> AsyncGenerator[LookSession]:
    """A planning agent on ``copy``, mounted read-only. The copy is never removed."""
    image = ensure_image(image_dir)
    container = Container(
        ContainerSpec(image, copy.work, network=network, readonly_workspace=True)
    )
    interpreter = Interpreter(container)
    proposals = ProposalState()
    budget = SearchBudget()
    extra = {"propose": make_propose(proposals)}
    if memory is not None:
        assert project is not None
        # ``recall`` saves nothing, so there is nothing to redact.
        extra["recall"] = make_memory_tools(memory, project, str)["recall"]
    if search is not None and network:
        extra["web_search"] = make_web_search(search, budget)
    tools = build_look_tools(container, interpreter, load_tool_descriptions(), extra)
    session = ChatSession(
        build_agent(llm, tools, load_planner_prompt(), None),
        PlanState(),
        max_llm_calls=LOOK_CALLS,
        container=container,
        search_budget=budget,
        memory=memory,
        project=project,
    )
    try:
        await container.start()
        yield LookSession(session, proposals)
    finally:
        try:
            await session.close()
        finally:
            await finish(stop_sandbox(container, interpreter))
