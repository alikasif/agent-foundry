"""Refund desk built with Microsoft Agent Framework.

Native pieces: a `HandoffBuilder` workflow (triage hands off to refund), a tool with
`approval_mode="always_require"`, `FileCheckpointStorage` to pause and resume,
`MCPStdioTool`, a `ContextProvider` for memory, function middleware for progress
events and built-in OpenTelemetry spans.
"""

import json
import sys
from collections.abc import AsyncIterable, Awaitable, Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from agent_framework import (
    Agent,
    AgentSession,
    Content,
    ContextProvider,
    FileCheckpointStorage,
    FunctionInvocationContext,
    FunctionMiddleware,
    FunctionTool,
    MCPStdioTool,
    MiddlewareTermination,
    SessionContext,
    SupportsAgentRun,
    Workflow,
    WorkflowEvent,
    tool,
)
from agent_framework.orchestrations import HandoffAgentUserRequest, HandoffBuilder
from agent_framework_openai import OpenAIChatCompletionClient
from pydantic import BaseModel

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
from refund_core.routing import provider_routing
from refund_core.tracing import trace_globally_to

OPENROUTER = "https://openrouter.ai/api/v1"
WORKFLOW = "refund_desk"


@dataclass
class Desk:
    """The customer and folder one workflow run works for."""

    customer_id: str
    state_dir: Path

    @property
    def ledger(self) -> Ledger:
        return Ledger(ledger_path(self.state_dir))

    @property
    def preference_file(self) -> Path:
        return self.state_dir / "memory" / f"{self.customer_id}.json"


class RefundResult(BaseModel):
    decision: RefundDecision | None = None
    decline_reason: str | None = None


def build_agent(
    state_dir: Path, model: str, trace_file: Path, api_key: str
) -> "MafAgent":
    """Create the refund agent; OpenRouter is reached as an OpenAI-compatible API."""
    client = OpenAIChatCompletionClient(
        model=model, api_key=api_key, base_url=OPENROUTER
    )
    options = {"extra_body": {"provider": provider_routing(model)}}
    # feature: tracing
    # The framework traces only through the process-wide tracer provider.
    trace_globally_to(trace_file)
    # end feature
    return MafAgent(state_dir, client, options)


class MafAgent:
    """A triage -> refund handoff workflow, checkpointed per thread."""

    tool_names = frozenset({"get_order", "remember_preference", "issue_refund"}) | {
        "refund_policy",  # from the MCP server
        "submit_result",  # the structured answer; it also carries a decline
    }

    def __init__(
        self, state_dir: Path, client: OpenAIChatCompletionClient, options: Any
    ) -> None:
        self._dir = state_dir
        self._client = client
        self._options = options

    async def start(
        self, thread_id: str, request: RefundRequest, on_event: OnEvent
    ) -> Outcome:
        desk = Desk(request.customer_id, self._dir)
        # feature: persistence
        thread = self._thread_file(thread_id)
        thread.parent.mkdir(parents=True, exist_ok=True)
        thread.write_text(json.dumps({"customer_id": desk.customer_id}), "utf-8")
        # end feature
        async with _policy_server() as policy:
            workflow = self._workflow(thread_id, desk, policy, on_event)
            return await _outcome(workflow.run(message=request.message, stream=True))

    async def resume(
        self, thread_id: str, approved: bool, on_event: OnEvent
    ) -> Outcome:
        # feature: persistence
        thread = self._thread_file(thread_id)
        if not thread.exists():
            raise ValueError(f"thread {thread_id} is not awaiting approval")
        desk = Desk(json.loads(thread.read_text("utf-8"))["customer_id"], self._dir)
        latest = await self._checkpoints(thread_id).get_latest(workflow_name=WORKFLOW)
        assert latest is not None  # written when the workflow paused
        # end feature
        async with _policy_server() as policy:
            workflow = self._workflow(thread_id, desk, policy, on_event)
            # feature: persistence
            restored = workflow.run(checkpoint_id=latest.checkpoint_id, stream=True)
            pending = [
                event async for event in restored if event.type == "request_info"
            ]
            # end feature
            # feature: hitl
            responses = {
                event.request_id: event.data.to_function_approval_response(approved)
                for event in pending
            }
            # end feature
            return await _outcome(workflow.run(responses=responses, stream=True))

    def _workflow(
        self, thread_id: str, desk: Desk, policy: MCPStdioTool, on_event: OnEvent
    ) -> Workflow:
        """Both agents, bound to this run's customer, MCP session and progress."""
        # HandoffBuilder requires per-call history persistence.
        common: dict[str, Any] = {
            "default_options": self._options,
            "require_per_service_call_history_persistence": True,
        }
        # feature: multi_agent
        triage = Agent(
            self._client,
            SYSTEM_PROMPTS["triage"]
            + " When the order exists, always hand off to the refund agent. If it "
            "does not, reply with a one-line reason.",
            name="triage",
            tools=[get_order],
            middleware=[Progress(on_event, "triage")],
            **common,
        )
        # end feature
        refund = Agent(
            self._client,
            SYSTEM_PROMPTS["refund"].replace(
                "call decline_refund", "submit a decline_reason"
            )
            + " Always finish by calling submit_result.",
            name="refund",
            description="Checks the refund policy and issues the refund.",
            tools=[get_order, *_desk_tools(desk), submit_result, policy],
            context_providers=[PreferenceMemory(desk)],
            middleware=[Progress(on_event, "refund")],
            **common,
        )
        # feature: multi_agent
        builder = HandoffBuilder(
            name=WORKFLOW,
            participants=[triage, refund],
            checkpoint_storage=self._checkpoints(thread_id),
        )
        return builder.with_start_agent(triage).add_handoff(triage, [refund]).build()
        # end feature

    def _checkpoints(self, thread_id: str) -> FileCheckpointStorage:
        return FileCheckpointStorage(self._dir / "checkpoints" / thread_id)

    def _thread_file(self, thread_id: str) -> Path:
        return self._dir / "threads" / f"{thread_id}.json"


async def _outcome(events: AsyncIterable[WorkflowEvent]) -> Outcome:
    """Run the workflow until it asks for something, then map that request."""
    requests = [event.data async for event in events if event.type == "request_info"]
    for request in requests:
        # feature: hitl
        if isinstance(request, Content) and request.function_call is not None:
            args = request.function_call.parse_arguments() or {}
            return AwaitingApproval(RefundProposal.model_validate(args))
        # end feature
        if isinstance(request, HandoffAgentUserRequest):
            return _final_answer(request)
    return Declined("no decision")


def _final_answer(request: HandoffAgentUserRequest) -> Outcome:
    """An agent finished its turn: use submit_result if it called it, else its text."""
    for message in request.agent_response.messages:
        for content in message.contents:
            if content.type == "function_call" and content.name == "submit_result":
                args = content.parse_arguments() or {}
                result = RefundResult.model_validate(args["result"])
                if result.decision is None:
                    reason = result.decline_reason or "no decision"
                    return Declined(redact_card_numbers(reason))
                summary = redact_card_numbers(result.decision.summary)
                decision = result.decision.model_copy(update={"summary": summary})
                return Completed(decision)
    return Declined(redact_card_numbers(request.agent_response.text or "no decision"))


# feature: mcp
def _policy_server() -> MCPStdioTool:
    """The policy MCP server; the caller opens and closes it around each run."""
    return MCPStdioTool(
        name="policy", command=sys.executable, args=["-m", "refund_core.policy_mcp"]
    )


# end feature


# feature: tools
@tool
def get_order(order_id: str) -> dict[str, object]:
    """Look up an order and its total."""
    order = find_order(order_id)
    return order.model_dump() if order else {"error": "No such order."}


# end feature


def _desk_tools(desk: Desk) -> list[FunctionTool]:
    """The tools that read or write this customer's ledger and memory."""

    # feature: hitl
    @tool(approval_mode="always_require")
    # end feature
    def issue_refund(
        order_id: str, amount_usd: float, method: Method, policy_id: str
    ) -> dict[str, str]:
        """Issue a refund; a human approves it first."""
        proposal = RefundProposal(
            order_id=order_id, amount_usd=amount_usd, method=method, policy_id=policy_id
        )
        # feature: guardrails
        # Runs after the human approved: approval happens before any tool code.
        if error := refund_error(proposal, desk.ledger.refunded_total(order_id)):
            return {"error": error}
        # end feature
        return {"refund_id": desk.ledger.refund(proposal)}

    # feature: memory
    @tool
    def remember_preference(method: Method) -> str:
        """Save how this customer wants refunds paid."""
        desk.preference_file.parent.mkdir(parents=True, exist_ok=True)
        desk.preference_file.write_text(json.dumps({"method": method}), "utf-8")
        return f"saved {method}"

    # end feature
    return [issue_refund, remember_preference]


# feature: structured_output
@tool
def submit_result(result: RefundResult) -> str:
    """Finish: submit the refund decision, or a decline_reason if there is none."""
    raise MiddlewareTermination(result="submitted")


# end feature


# feature: memory
class PreferenceMemory(ContextProvider):
    """Adds the customer's saved refund preference to the refund agent's prompt."""

    def __init__(self, desk: Desk) -> None:
        super().__init__("preference")
        self._file = desk.preference_file

    async def before_run(
        self,
        *,
        agent: SupportsAgentRun,
        session: AgentSession,
        context: SessionContext,
        state: dict[str, Any],
    ) -> None:
        if self._file.exists():
            method = json.loads(self._file.read_text("utf-8"))["method"]
            known = f"Known refund preference for this customer: {method}."
            context.extend_instructions(self.source_id, known)


# end feature


# feature: streaming
class Progress(FunctionMiddleware):
    """Reports each tool call and its result as a progress event."""

    def __init__(self, on_event: OnEvent, agent: str) -> None:
        self._on_event = on_event
        self._agent = agent

    async def process(
        self,
        context: FunctionInvocationContext,
        call_next: Callable[[], Awaitable[None]],
    ) -> None:
        name = context.function.name
        await self._say(f"calls {name}({context.arguments})")
        await call_next()
        await self._say(f"{name} -> {_shown(context.result)}")

    async def _say(self, text: str) -> None:
        await self._on_event(Event(self._agent, redact_card_numbers(text)))


def _shown(result: object) -> str:
    """Tool results arrive as a list of Content; show their text."""
    if isinstance(result, list):
        return " ".join(
            item.text if isinstance(item, Content) and item.text else str(item)
            for item in result
        )
    return str(result)


# end feature
