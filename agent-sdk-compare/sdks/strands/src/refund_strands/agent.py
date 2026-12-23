"""Refund desk built with AWS Strands Agents.

Native pieces: a `Swarm` (triage hands off to refund), a `BeforeToolCallEvent` hook that
checks the refund and then raises an interrupt for approval, `FileSessionManager` to
resume the swarm, `MCPClient`, a `MemoryManager` over a `FileMemoryStore`,
`structured_output_model`, hooks for progress events and built-in OpenTelemetry spans.
"""

import json
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from mcp import stdio_client
from pydantic import BaseModel
from strands import Agent, tool
from strands.agent import AgentResult
from strands.hooks import (
    AfterToolCallEvent,
    BeforeToolCallEvent,
    HookProvider,
    HookRegistry,
)
from strands.memory import (
    InjectionFormatContext,
    InjectionQueryContext,
    MemoryManager,
)
from strands.models.openai import OpenAIModel
from strands.multiagent import Swarm
from strands.multiagent.base import MultiAgentResult, Status
from strands.session import SnapshotSessionManager
from strands.storage import LocalFileStorage
from strands.tools.mcp import MCPClient
from strands.types.tools import AgentTool
from strands.vended_memory_stores.file_memory_store import FileMemoryStore

from refund_core.contract import (
    SYSTEM_PROMPTS,
    AwaitingApproval,
    Completed,
    Declined,
    Event,
    Method,
    OnEvent,
    Outcome,
    RefundDecision,
    RefundProposal,
    RefundRequest,
)
from refund_core.guardrails import redact_card_numbers, refund_error
from refund_core.orders import Ledger, ledger_path
from refund_core.orders import get_order as find_order
from refund_core.policy_mcp import POLICY_SERVER_PARAMS
from refund_core.routing import provider_routing
from refund_core.tracing import trace_globally_to

OPENROUTER = "https://openrouter.ai/api/v1"
APPROVAL = "refund-approval"
MEMORY_QUERY = "refund preference"


@dataclass
class Desk:
    """The customer and folder one swarm run works for."""

    customer_id: str
    state_dir: Path

    @property
    def ledger(self) -> Ledger:
        return Ledger(ledger_path(self.state_dir))


class RefundResult(BaseModel):
    """The refund decision, or why there is none."""

    decision: RefundDecision | None = None
    decline_reason: str | None = None


def build_agent(
    state_dir: Path, model: str, trace_file: Path, api_key: str
) -> "StrandsAgent":
    """Create the refund agent; OpenRouter is reached as an OpenAI-compatible API."""
    chat = OpenAIModel(
        client_args={"api_key": api_key, "base_url": OPENROUTER},
        model_id=model,
        params={"extra_body": {"provider": provider_routing(model)}},
    )
    # feature: tracing
    # Strands traces only through the process-wide tracer provider.
    trace_globally_to(trace_file)
    # end feature
    return StrandsAgent(state_dir, chat)


class StrandsAgent:
    """A triage -> refund swarm, saved per thread by its session manager."""

    tool_names = frozenset({"get_order", "remember_preference", "issue_refund"}) | {
        "refund_policy"  # from the MCP server; declining is part of the output model
    }

    def __init__(self, state_dir: Path, chat: OpenAIModel) -> None:
        self._dir = state_dir
        self._chat = chat

    async def start(
        self, thread_id: str, request: RefundRequest, on_event: OnEvent
    ) -> Outcome:
        desk = Desk(request.customer_id, self._dir)
        with _policy_server() as policy:
            swarm = self._swarm(thread_id, desk, policy.list_tools_sync(), on_event)
            result = await swarm.invoke_async(request.message)
        return self._outcome(thread_id, desk, result)

    async def resume(
        self, thread_id: str, approved: bool, on_event: OnEvent
    ) -> Outcome:
        # feature: persistence
        path = self._thread_file(thread_id)
        if not path.exists():
            raise ValueError(f"thread {thread_id} is not awaiting approval")
        thread = json.loads(path.read_text("utf-8"))
        desk = Desk(thread["customer_id"], self._dir)
        # end feature
        # feature: hitl
        answer = {"interruptId": thread["interrupt_id"], "response": approved}
        # end feature
        with _policy_server() as policy:
            # The session manager restores the paused swarm for this thread.
            swarm = self._swarm(thread_id, desk, policy.list_tools_sync(), on_event)
            result = await swarm.invoke_async([{"interruptResponse": answer}])
        return self._outcome(thread_id, desk, result)

    def _swarm(
        self,
        thread_id: str,
        desk: Desk,
        policy: Sequence[AgentTool],
        on_event: OnEvent,
    ) -> Swarm:
        """Both agents, bound to this run's customer, MCP session and progress."""
        progress = Progress(on_event)
        # feature: multi_agent
        triage = Agent(
            model=self._chat,
            name="triage",
            system_prompt=SYSTEM_PROMPTS["triage"]
            + " When the order exists, always hand off to the refund agent. If it "
            "does not, reply with a one-line reason.",
            tools=[get_order],
            hooks=[progress],
            callback_handler=None,
        )
        # end feature
        memory = _preferences(desk)
        refund = Agent(
            model=self._chat,
            name="refund",
            description="Checks the refund policy and issues the refund.",
            system_prompt=SYSTEM_PROMPTS["refund"].replace(
                "call decline_refund", "give a decline_reason in your answer"
            ),
            tools=[get_order, _issue_refund(desk.ledger), _remember(memory), *policy],
            plugins=[_memory_manager(memory)],
            hooks=[progress, RefundGate(desk.ledger)],
            # feature: structured_output
            structured_output_model=RefundResult,
            # end feature
            callback_handler=None,
        )
        # feature: persistence
        storage = LocalFileStorage(str(self._dir / "sessions"))
        sessions = SnapshotSessionManager(thread_id, storage=storage)
        # end feature
        # feature: multi_agent
        return Swarm([triage, refund], entry_point=triage, session_manager=sessions)
        # end feature

    def _outcome(self, thread_id: str, desk: Desk, result: MultiAgentResult) -> Outcome:
        """Pause on the approval interrupt, otherwise map the refund agent's answer."""
        if result.status == Status.INTERRUPTED:
            interrupt = result.interrupts[0]
            # feature: persistence
            thread = {"customer_id": desk.customer_id, "interrupt_id": interrupt.id}
            self._save_thread(thread_id, thread)
            # end feature
            # feature: hitl
            return AwaitingApproval(RefundProposal.model_validate(interrupt.reason))
            # end feature
        self._thread_file(thread_id).unlink(missing_ok=True)
        return _answer(result)

    def _save_thread(self, thread_id: str, thread: dict[str, Any]) -> None:
        path = self._thread_file(thread_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(thread), "utf-8")

    def _thread_file(self, thread_id: str) -> Path:
        return self._dir / "threads" / f"{thread_id}.json"


def _answer(result: MultiAgentResult) -> Outcome:
    """The refund agent's typed answer, or triage's reply when there is none."""
    refund = result.results.get("refund")
    answer = refund.result if refund else None
    output = answer.structured_output if isinstance(answer, AgentResult) else None
    if isinstance(output, RefundResult) and output.decision is not None:
        summary = redact_card_numbers(output.decision.summary)
        return Completed(output.decision.model_copy(update={"summary": summary}))
    if isinstance(output, RefundResult):
        return Declined(redact_card_numbers(output.decline_reason or "no decision"))
    triage = result.results.get("triage")
    reason = str(triage.result).strip() if triage else "no decision"
    return Declined(redact_card_numbers(reason))


# feature: mcp
def _policy_server() -> MCPClient:
    """The policy MCP server; the caller opens and closes it around each run."""
    return MCPClient(lambda: stdio_client(POLICY_SERVER_PARAMS))


# end feature


# feature: tools
@tool
def get_order(order_id: str) -> dict[str, object]:
    """Look up an order and its total."""
    order = find_order(order_id)
    return order.model_dump() if order else {"error": "No such order."}


# end feature


def _issue_refund(ledger: Ledger) -> AgentTool:
    @tool
    def issue_refund(
        order_id: str, amount_usd: float, method: Method, policy_id: str
    ) -> dict[str, str]:
        """Issue a refund; a human approves it first."""
        proposal = RefundProposal(
            order_id=order_id, amount_usd=amount_usd, method=method, policy_id=policy_id
        )
        return {"refund_id": ledger.refund(proposal)}

    return issue_refund


class RefundGate(HookProvider):
    """Checks each issue_refund call, then asks a human before it runs."""

    def __init__(self, ledger: Ledger) -> None:
        self._ledger = ledger

    def register_hooks(self, registry: HookRegistry, **kwargs: Any) -> None:
        registry.add_callback(BeforeToolCallEvent, self.check)

    def check(self, event: BeforeToolCallEvent) -> None:
        if event.tool_use["name"] != "issue_refund":
            return
        proposal = RefundProposal.model_validate(event.tool_use["input"])
        # feature: guardrails
        refunded = self._ledger.refunded_total(proposal.order_id)
        if error := refund_error(proposal, refunded):
            event.cancel_tool = error
            return
        # end feature
        # feature: hitl
        if event.interrupt(APPROVAL, reason=proposal.model_dump()) is not True:
            event.cancel_tool = "The human rejected this refund."
        # end feature


# feature: memory
def _preferences(desk: Desk) -> FileMemoryStore:
    """This customer's long-term memory, as markdown files in the state folder."""
    storage = LocalFileStorage(str(desk.state_dir / "memory"))
    return FileMemoryStore(name=desk.customer_id, storage=storage)


def _memory_manager(store: FileMemoryStore) -> MemoryManager:
    """Injects the saved preference into every model call of the refund agent."""
    return MemoryManager(
        stores=[store],
        search_tool_config=False,
        # Injection is per model call; the default (user turns only) misses the
        # tool-loop calls where the refund method is chosen.
        injection={
            "trigger": "everyTurn",
            "query": _preference_query,
            "format": _known_preference,
        },
    )


def _preference_query(context: InjectionQueryContext, **kwargs: Any) -> str:
    return MEMORY_QUERY


def _known_preference(context: InjectionFormatContext, **kwargs: Any) -> str:
    """Say the latest saved preference the way the other SDKs' prompts do."""
    saved = [
        line.split(":", 1)[1].strip()
        for entry in context.entries
        for line in entry.content.splitlines()
        if line.startswith(f"{MEMORY_QUERY}:")
    ]
    return f"Known refund preference for this customer: {saved[-1]}." if saved else ""


def _remember(store: FileMemoryStore) -> AgentTool:
    @tool
    async def remember_preference(method: Method) -> str:
        """Save how this customer wants refunds paid."""
        await store.add(f"# Refund preference\n{MEMORY_QUERY}: {method}")
        return f"saved {method}"

    return remember_preference


# end feature


# feature: streaming
class Progress(HookProvider):
    """Reports each tool call and its result as a progress event."""

    def __init__(self, on_event: OnEvent) -> None:
        self._on_event = on_event

    def register_hooks(self, registry: HookRegistry, **kwargs: Any) -> None:
        registry.add_callback(BeforeToolCallEvent, self.before)
        registry.add_callback(AfterToolCallEvent, self.after)

    async def before(self, event: BeforeToolCallEvent) -> None:
        use = event.tool_use
        await self._say(event.agent.name, f"calls {use['name']}({use['input']})")

    async def after(self, event: AfterToolCallEvent) -> None:
        parts = [
            part.get("text") or part.get("json") for part in event.result["content"]
        ]
        shown = " ".join(str(part) for part in parts)
        await self._say(event.agent.name, f"{event.tool_use['name']} -> {shown}")

    async def _say(self, agent: str, text: str) -> None:
        await self._on_event(Event(agent, redact_card_numbers(text)))


# end feature
