"""Refund desk built with Pydantic AI (v2).

Native pieces: typed `output_type`, tools that raise `ApprovalRequired` and end the run
with `DeferredToolRequests`, a serialisable `Conversation` for resume, `MCPToolset`,
`event_stream_handler` for progress, built-in OpenTelemetry instrumentation.
"""

import json
import sys
from collections.abc import AsyncIterable
from dataclasses import dataclass
from pathlib import Path

from fastmcp.client.transports import StdioTransport
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from pydantic import BaseModel
from pydantic_ai import (
    Agent,
    AgentStreamEvent,
    ApprovalRequired,
    Conversation,
    ConversationTypeAdapter,
    DeferredToolRequests,
    FunctionToolCallEvent,
    FunctionToolResultEvent,
    InstrumentationSettings,
    ModelRetry,
    RunContext,
    Tool,
    ToolOutput,
)
from pydantic_ai.capabilities import Instrumentation
from pydantic_ai.mcp import MCPToolset
from pydantic_ai.models.openrouter import (
    OpenRouterModel,
    OpenRouterModelSettings,
    OpenRouterProviderConfig,
)
from pydantic_ai.providers.openrouter import OpenRouterProvider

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
from refund_core.tracing import JsonlSpanExporter


@dataclass
class Desk:
    """Dependencies every tool and dynamic instruction receives."""

    customer_id: str
    state_dir: Path
    on_event: OnEvent

    @property
    def ledger(self) -> Ledger:
        return Ledger(ledger_path(self.state_dir))

    @property
    def preference_file(self) -> Path:
        return self.state_dir / "memory" / f"{self.customer_id}.json"


class TriageResult(BaseModel):
    """The order the customer means; None when there is no such order."""

    order_id: str | None


class RefundResult(BaseModel):
    decision: RefundDecision | None = None
    decline_reason: str | None = None


def build_agent(
    state_dir: Path, model: str, trace_file: Path, api_key: str
) -> "PydanticAIAgent":
    """Create the refund agent backed by OpenRouter."""
    chat = OpenRouterModel(
        model,
        provider=OpenRouterProvider(api_key=api_key),
        settings=OpenRouterModelSettings(
            openrouter_provider=OpenRouterProviderConfig(**provider_routing(model))
        ),
    )
    # feature: tracing
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(JsonlSpanExporter(trace_file)))
    instrument = InstrumentationSettings(tracer_provider=provider)
    # end feature
    return PydanticAIAgent(state_dir, chat, instrument)


class PydanticAIAgent:
    """Triage agent, then (in code) the refund agent; approvals pause the run."""

    tool_names = frozenset({"get_order", "remember_preference", "issue_refund"}) | {
        "refund_policy"  # from the MCP server; declining is part of the output type
    }

    def __init__(
        self,
        state_dir: Path,
        chat: OpenRouterModel,
        instrument: InstrumentationSettings,
    ) -> None:
        self._dir = state_dir
        # feature: multi_agent
        self._triage = Agent(
            chat,
            name="triage",
            deps_type=Desk,
            output_type=ToolOutput(TriageResult, strict=True),
            instructions=SYSTEM_PROMPTS["triage"]
            + " Reply with the order_id, or null if there is no such order.",
            tools=[Tool(get_order, strict=True)],
            capabilities=[Instrumentation(instrument)],
        )
        # end feature
        self._refund = Agent(
            chat,
            name="refund",
            deps_type=Desk,
            # feature: structured_output
            output_type=[ToolOutput(RefundResult, strict=True), DeferredToolRequests],
            # end feature
            instructions=refund_instructions,
            # Strict like the MCP tool: some providers reject a strict/non-strict mix.
            tools=[
                Tool(get_order, strict=True),
                Tool(remember_preference, strict=True),
                Tool(issue_refund, strict=True),
            ],
            toolsets=[_policy_server()],
            capabilities=[Instrumentation(instrument)],
        )

    async def start(
        self, thread_id: str, request: RefundRequest, on_event: OnEvent
    ) -> Outcome:
        desk = Desk(request.customer_id, self._dir, on_event)
        triage = await self._triage.run(
            request.message, deps=desk, event_stream_handler=stream_events
        )
        if not triage.output.order_id:
            return Declined("no such order")
        # feature: multi_agent
        brief = f"Customer message: {request.message}\nOrder: {triage.output.order_id}"
        await on_event(Event("triage", f"hands off order {triage.output.order_id}"))
        # end feature
        result = await self._refund.run(
            brief, deps=desk, event_stream_handler=stream_events
        )
        return self._outcome(thread_id, desk, result.output, result.conversation)

    async def resume(
        self, thread_id: str, approved: bool, on_event: OnEvent
    ) -> Outcome:
        # feature: persistence
        path = self._thread_file(thread_id)
        if not path.exists():
            raise ValueError(f"thread {thread_id} is not awaiting approval")
        saved = json.loads(path.read_text(encoding="utf-8"))
        path.unlink()
        conversation = ConversationTypeAdapter.validate_json(saved["conversation"])
        # end feature
        requests = conversation.deferred_tool_requests
        assert requests is not None  # saved only while an approval is pending
        # feature: hitl
        approvals = {call.tool_call_id: approved for call in requests.approvals}
        results = requests.build_results(approvals=approvals)
        # end feature
        desk = Desk(saved["customer_id"], self._dir, on_event)
        result = await self._refund.run(
            conversation=conversation,
            deferred_tool_results=results,
            deps=desk,
            event_stream_handler=stream_events,
        )
        return self._outcome(thread_id, desk, result.output, result.conversation)

    def _outcome(
        self,
        thread_id: str,
        desk: Desk,
        output: RefundResult | DeferredToolRequests,
        conversation: Conversation,
    ) -> Outcome:
        """Pause on pending approvals, otherwise map the typed result."""
        if isinstance(output, DeferredToolRequests):
            # feature: persistence
            saved = {
                "customer_id": desk.customer_id,
                "conversation": ConversationTypeAdapter.dump_json(
                    conversation
                ).decode(),
            }
            self._thread_file(thread_id).parent.mkdir(parents=True, exist_ok=True)
            self._thread_file(thread_id).write_text(json.dumps(saved), encoding="utf-8")
            # end feature
            # feature: hitl
            args = output.approvals[0].args_as_dict()
            return AwaitingApproval(RefundProposal.model_validate(args))
            # end feature
        if output.decision is None:
            return Declined(redact_card_numbers(output.decline_reason or "no decision"))
        summary = redact_card_numbers(output.decision.summary)
        return Completed(output.decision.model_copy(update={"summary": summary}))

    def _thread_file(self, thread_id: str) -> Path:
        return self._dir / "threads" / f"{thread_id}.json"


# feature: mcp
def _policy_server() -> MCPToolset[Desk]:
    transport = StdioTransport(sys.executable, ["-m", "refund_core.policy_mcp"])
    return MCPToolset(transport)


# end feature


# feature: tools
def get_order(order_id: str) -> dict[str, object]:
    """Look up an order and its total."""
    order = find_order(order_id)
    return order.model_dump() if order else {"error": "No such order."}


# end feature


def issue_refund(
    ctx: RunContext[Desk],
    order_id: str,
    amount_usd: float,
    method: Method,
    policy_id: str,
) -> dict[str, str]:
    """Issue a refund; a human approves it first."""
    proposal = RefundProposal(
        order_id=order_id, amount_usd=amount_usd, method=method, policy_id=policy_id
    )
    ledger = ctx.deps.ledger
    # feature: guardrails
    if error := refund_error(proposal, ledger.refunded_total(order_id)):
        raise ModelRetry(error)
    # end feature
    # feature: hitl
    if not ctx.tool_call_approved:
        raise ApprovalRequired()
    # end feature
    return {"refund_id": ledger.refund(proposal)}


# feature: memory
def remember_preference(ctx: RunContext[Desk], method: Method) -> str:
    """Save how this customer wants refunds paid."""
    path = ctx.deps.preference_file
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"method": method}), encoding="utf-8")
    return f"saved {method}"


def refund_instructions(ctx: RunContext[Desk]) -> str:
    """The refund prompt plus this customer's saved preference, if any."""
    path = ctx.deps.preference_file
    if not path.exists():
        return SYSTEM_PROMPTS["refund"]
    method = json.loads(path.read_text(encoding="utf-8"))["method"]
    known = f"Known refund preference for this customer: {method}."
    return f"{SYSTEM_PROMPTS['refund']}\n{known}"


# end feature


# feature: streaming
async def stream_events(
    ctx: RunContext[Desk], events: AsyncIterable[AgentStreamEvent]
) -> None:
    """Turn tool calls and results into progress events."""
    agent = ctx.agent.name if ctx.agent and ctx.agent.name else "agent"
    async for event in events:
        if isinstance(event, FunctionToolCallEvent):
            text = f"calls {event.part.tool_name}({event.part.args})"
        elif isinstance(event, FunctionToolResultEvent):
            text = f"{event.part.tool_name} -> {event.part.content}"
        else:
            continue
        await ctx.deps.on_event(Event(agent, redact_card_numbers(text)))


# end feature
