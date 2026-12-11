"""One chat: the agent, its history, and the sandbox that lives as long as it does."""

import asyncio
import uuid
from collections.abc import AsyncGenerator, Callable, Coroutine, Iterator
from contextlib import aclosing, asynccontextmanager, suppress
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from google.adk.agents.llm_agent import LlmAgent
from google.adk.agents.run_config import RunConfig
from google.adk.events.event import Event
from google.adk.models.base_llm import BaseLlm
from google.adk.runners import Runner
from google.adk.sessions.in_memory_session_service import InMemorySessionService
from google.genai import types

from harness.agent.build import build_agent
from harness.agent.notes import block as notes_block
from harness.agent.notes import relevant_notes
from harness.memory.store import MemoryStore
from harness.prompts.load import load_system_prompt, load_tool_descriptions
from harness.sandbox.channel import finish
from harness.sandbox.container import (
    Container,
    ContainerSpec,
    ExecResult,
    SandboxError,
    ensure_image,
)
from harness.sandbox.interpreter import Interpreter
from harness.sandbox.shell import run_bash
from harness.search.model import SearchFn
from harness.tools.ask.tool import Asked, AskState, make_ask_user
from harness.tools.memory.tool import make_memory_tools
from harness.tools.plan.tool import PlanState
from harness.tools.registry import build_tools
from harness.tools.search.tool import SearchBudget, make_web_search
from harness.workspace.changes import find_changes
from harness.workspace.snapshot import SessionCopy, create_copy, remove_copy

_APP = _USER = "sih"
_CANCEL_LIMIT_S = 30
_CLOSE_LIMIT_S = 10
# -f: a tracked file that .gitignore names was copied too, and belongs in it.
_BASELINE = (
    "git init -q && git add -A -f && "
    "git -c user.name=sih -c user.email=sih@localhost "
    "commit -q --allow-empty -m baseline"
)
# Far over a code call's limit: a copy may hold 20,000 files and 500 MB.
_BASELINE_TIMEOUT_S = 600


@dataclass(frozen=True)
class Step:
    """One thing that happened in a turn.

    ``kind`` is "text", "tool_call", "tool_result", "usage", "memory" or "error".
    ``name`` is the tool's, if any. ``data`` is ``{"text"}``, the arguments, the
    result, ``{"prompt", "output", "cached"}`` (token counts of one model
    response; the output count holds reasoning tokens, and ``cached`` is part of
    ``prompt``), ``{"ids"}`` (the notes added to the message; ids only, never
    their text), ``{"error"}`` (the memory could not be searched) or
    ``{"message"}``.
    """

    kind: str
    name: str
    data: dict


def _failed(message: str) -> Step:
    return Step("error", "", {"message": message})


def _steps(event: Event) -> Iterator[Step]:
    if event.partial:
        return
    if event.error_code or event.error_message:
        yield _failed(f"{event.error_code}: {event.error_message}")
    for part in (event.content.parts if event.content else None) or []:
        if part.thought:
            continue
        if call := part.function_call:
            yield Step("tool_call", call.name or "", dict(call.args or {}))
        elif answer := part.function_response:
            yield Step("tool_result", answer.name or "", dict(answer.response or {}))
        elif part.text:
            yield Step("text", "", {"text": part.text})
    if (used := event.usage_metadata) is not None:
        yield Step(
            "usage",
            "",
            {
                "prompt": used.prompt_token_count or 0,
                "output": used.candidates_token_count or 0,
                "cached": used.cached_content_token_count or 0,
            },
        )


class ChatSession:
    """A conversation with the agent. One turn at a time.

    With a ``container``, it is frozen between turns, so that nothing left running
    there can change the copy while the user reads a diff or applies it.
    """

    def __init__(
        self,
        agent: LlmAgent,
        plan_state: PlanState,
        *,
        max_llm_calls: int = 30,
        container: Container | None = None,
        copy: SessionCopy | None = None,
        search_budget: SearchBudget | None = None,
        memory: MemoryStore | None = None,
        project: str | None = None,
        ask_state: AskState | None = None,
    ) -> None:
        if memory is not None and not project:
            raise ValueError("memory needs the key of the project")
        self._memory = memory
        self._project = project or ""
        self._runner = Runner(
            app_name=_APP,
            agent=agent,
            session_service=InMemorySessionService(),
            auto_create_session=True,
        )
        self._session_id = uuid.uuid4().hex
        self._plan_state = plan_state
        self._search_budget = search_budget
        self._ask_state = ask_state or AskState()
        self._run_config = RunConfig(max_llm_calls=max_llm_calls)
        self._container = container
        self._copy = copy
        self._turn: asyncio.Task | None = None
        self._pause_failed = False

    @property
    def copy(self) -> SessionCopy:
        """What the agent works on."""
        if self._copy is None:
            raise ValueError("this session was made without a copy")
        return self._copy

    @property
    def plan_text(self) -> str:
        """The current plan, as the model made it; empty if there is none."""
        return self._plan_state.text()

    @property
    def pause_failed(self) -> bool:
        """Whether the sandbox ever failed to freeze: code may still run there."""
        return self._pause_failed

    def adopt_plan(self, understanding: str, steps: list[str]) -> None:
        """Replace the plan with one the user approved."""
        self._plan_state.record(understanding, steps, 0)
        self._plan_state.save()

    def start_asking(self) -> None:
        """Let the agent use ``ask_user``, until ``take_question``."""
        self._ask_state.start()

    def take_question(self) -> Asked | None:
        return self._ask_state.take()

    async def run_command(self, command: str, timeout_s: float) -> ExecResult:
        """Run a command in the sandbox, between turns."""
        assert self._container is not None
        try:
            await self._unpause()
            return await run_bash(self._container, command, timeout_s=timeout_s)
        finally:
            await finish(self._pause())

    async def send(self, message: str) -> AsyncGenerator[Step]:
        """Run one turn. A failure is an ``error`` step, and the chat goes on.

        Read it to its end, or close it (``contextlib.aclosing``): that is what
        ends the turn. Raises ``SandboxError`` if a cancelled or closed turn
        could not freeze the sandbox.
        """
        self._plan_state.reset()  # the flag only: the plan itself carries over
        if self._search_budget is not None:
            self._search_budget.reset()
        self._turn = asyncio.current_task()
        reported = None
        try:
            try:
                try:
                    await self._unpause()
                    parts, noted = await self._with_notes(message)
                    if noted is not None:
                        yield noted
                    async with aclosing(self._events(parts)) as events:
                        async for event in events:
                            for step in _steps(event):
                                if step.kind == "error":
                                    reported = step
                                yield step
                except Exception as error:  # noqa: BLE001 - the chat must go on
                    failed = _failed(f"{type(error).__name__}: {error}")
                    if failed != reported:  # ADK may have sent it as an event too
                        yield failed
            except BaseException:  # cancelled or closed
                await finish(self._pause())
                raise
            try:
                await finish(self._pause())
            except SandboxError as error:
                yield _failed(f"The sandbox was not paused: {error}")
        finally:
            self._turn = None

    async def close(self) -> None:
        """Cancel the running turn, if another task runs one, and close ADK."""
        turn = self._turn
        try:
            if turn and turn is not asyncio.current_task() and not turn.done():
                turn.cancel()
                done, _ = await asyncio.wait([turn], timeout=_CANCEL_LIMIT_S)
                if not done:
                    raise TimeoutError("the running turn did not stop")
        finally:
            await self._runner.close()

    async def _with_notes(self, message: str) -> tuple[list[str], Step | None]:
        """The parts of the message, and a ``memory`` step if notes were looked at.

        The user's text is always the first part, unchanged. Notes, if any are
        relevant, are a second part: never the system instruction, which would
        break the provider's prompt cache.
        """
        if self._memory is None:
            return [message], None
        notes, failed = await relevant_notes(self._memory, self._project, message)
        if failed is not None:
            return [message], Step("memory", "", {"error": failed})
        if not notes:
            return [message], None
        step = Step("memory", "", {"ids": [note.id for note in notes]})
        return [message, notes_block(notes)], step

    def _events(self, parts: list[str]):
        content = types.Content(role="user", parts=[types.Part(text=p) for p in parts])
        return self._runner.run_async(
            user_id=_USER,
            session_id=self._session_id,
            new_message=content,
            run_config=self._run_config,
        )

    async def _pause(self) -> None:
        if self._container is not None:
            try:
                await self._container.pause()
            except BaseException:
                # Noted here: a cancel waiting meanwhile would hide the error.
                self._pause_failed = True
                raise

    async def _unpause(self) -> None:
        if self._container is not None:
            # To its end: a client left behind could resume after the next pause.
            await finish(self._container.unpause())


async def _commit_baseline(container: Container) -> None:
    """A repository for the agent, made in the container: never on the host."""
    result = await run_bash(container, _BASELINE, timeout_s=_BASELINE_TIMEOUT_S)
    if result.exit_code != 0:
        reason = result.output.strip() or result.error
        raise SandboxError(f"the baseline commit failed: {reason}")


async def stop_sandbox(container: Container, interpreter: Interpreter) -> None:
    """End what runs there. Raises if the container would not stop."""
    # Neither matters if it fails: removing the container ends everything in it.
    with suppress(Exception):
        await container.unpause()  # a frozen container takes no signals
    with suppress(Exception):
        # It waits for a running call, hence the limit.
        await asyncio.wait_for(interpreter.close(), _CLOSE_LIMIT_S)
    await container.stop()


async def _release(
    container: Container, interpreter: Interpreter, copy: SessionCopy
) -> None:
    """Stop what ran, and remove the copy if nothing in it is left to apply.

    If the container would not stop, this raises and the copy stays: what still
    runs there may yet write to it.
    """
    await stop_sandbox(container, interpreter)
    # If the changes cannot be found, this raises and the copy stays.
    if not find_changes(copy):
        remove_copy(copy)


def _web_search(
    search: SearchFn | None, network: bool, budget: SearchBudget
) -> Callable[..., Coroutine[Any, Any, dict]] | None:
    """The ``web_search`` tool; None, so the model never sees it, without a search
    function (no key) or with ``--no-network``."""
    if search is None or not network:
        return None
    return make_web_search(search, budget)


def _memory_tools(
    memory: MemoryStore | None, project: str | None, redact: Callable[[str], str] | None
) -> dict[str, Callable[..., Coroutine[Any, Any, dict]]] | None:
    """The four memory tools; None, so the model never sees them, without a store."""
    if memory is None:
        return None
    if not project or redact is None:
        raise ValueError("memory needs the key of the project and a redact function")
    return make_memory_tools(memory, project, redact)


@asynccontextmanager
async def open_session(
    llm: BaseLlm,
    source: Path,
    *,
    network: bool,
    image_dir: Path,
    sessions_dir: Path,
    search: SearchFn | None = None,
    memory: MemoryStore | None = None,
    project: str | None = None,
    redact: Callable[[str], str] | None = None,
) -> AsyncGenerator[ChatSession]:
    """A chat about a copy of ``source``, in a sandbox of its own.

    ``search`` runs web searches for the ``web_search`` tool; it is used only with
    ``network``. ``memory`` holds the notes of the chat's ``project`` (its key):
    the ``remember``, ``recall``, ``update`` and ``forget`` tools exist only with
    it, and ``redact`` removes secrets from what they save.

    May be entered and left from different tasks of one event loop. On leaving,
    the copy is removed unless it holds changes.
    """
    memory_tools = _memory_tools(memory, project, redact)
    image = ensure_image(image_dir)
    copy = create_copy(source, sessions_dir)
    container = Container(ContainerSpec(image, copy.work, network=network))
    interpreter = Interpreter(container)
    chat = None
    # No task group or timeout may span the yield: it would belong to one task.
    try:
        await container.start()
        await _commit_baseline(container)
        await container.pause()
        plan_state = PlanState(copy.plan)
        descriptions = load_tool_descriptions()
        budget = SearchBudget()
        web_search = _web_search(search, network, budget)
        ask_state = AskState()
        tools = build_tools(
            container,
            interpreter,
            plan_state,
            descriptions,
            web_search,
            memory_tools,
            extra={"ask_user": make_ask_user(ask_state)},
        )
        agent = build_agent(llm, tools, load_system_prompt(), plan_state)
        chat = ChatSession(
            agent,
            plan_state,
            container=container,
            copy=copy,
            search_budget=budget,
            memory=memory,
            project=project,
            ask_state=ask_state,
        )
        yield chat
    finally:
        try:
            if chat is not None:
                await chat.close()
        finally:
            await finish(_release(container, interpreter, copy))
