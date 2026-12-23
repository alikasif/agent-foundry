"""Refund desk built with the OpenAI Agents SDK.

Native pieces: handoffs, `needs_approval` tools with a serialisable `RunState`, a tool
input guardrail checked before approval, `MCPServerStdio`, `output_type`,
`run_streamed`, and trace processors (bridged to OpenTelemetry here).
"""

import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from agents import (
    Agent,
    FunctionToolResult,
    ModelSettings,
    OpenAIChatCompletionsModel,
    RunConfig,
    RunContextWrapper,
    Runner,
    RunState,
    ToolGuardrailFunctionOutput,
    ToolInputGuardrailData,
    ToolsToFinalOutputResult,
    TracingProcessor,
    function_tool,
    set_trace_processors,
    tool_input_guardrail,
)
from agents.items import (
    ItemHelpers,
    MessageOutputItem,
    ToolCallItem,
    ToolCallOutputItem,
)
from agents.mcp import MCPServerStdio
from agents.result import RunResultStreaming
from agents.run import ToolExecutionConfig
from agents.stream_events import RunItemStreamEvent
from agents.tracing import Span, Trace
from agents.tracing.span_data import AgentSpanData, FunctionSpanData, GenerationSpanData
from openai import AsyncOpenAI
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from pydantic import BaseModel

from refund_core.contract import (
    MAX_TURNS,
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
from refund_core.tracing import AGENT_NAME, OPERATION, JsonlSpanExporter


@dataclass
class Desk:
    """Run context every tool receives."""

    customer_id: str
    state_dir: Path

    @property
    def ledger(self) -> Ledger:
        return Ledger(ledger_path(self.state_dir))

    @property
    def preference_file(self) -> Path:
        return self.state_dir / "memory" / f"{self.customer_id}.json"


class RefundResult(BaseModel):
    """Final output of either agent: a decision, or why there is none."""

    decision: RefundDecision | None = None
    decline_reason: str | None = None


def build_agent(
    state_dir: Path, model: str, trace_file: Path, api_key: str
) -> "OpenAIAgentsAgent":
    """Create the refund agent backed by OpenRouter's OpenAI-compatible API."""
    client = AsyncOpenAI(api_key=api_key, base_url="https://openrouter.ai/api/v1")
    chat = OpenAIChatCompletionsModel(model=model, openai_client=client)
    run_config = RunConfig(
        model_settings=ModelSettings(extra_body={"provider": provider_routing(model)}),
        # feature: guardrails
        tool_execution=ToolExecutionConfig(pre_approval_tool_input_guardrails=True),
        # end feature
    )
    return OpenAIAgentsAgent(state_dir, chat, trace_file, run_config)


class OpenAIAgentsAgent:
    """Triage agent hands off to a refund agent; paused runs are saved as RunState."""

    # refund_policy is served by the MCP server; decline is part of the output type.
    tool_names = frozenset({"get_order", "remember_preference", "issue_refund"}) | {
        "refund_policy"
    }

    def __init__(
        self,
        state_dir: Path,
        chat: OpenAIChatCompletionsModel,
        trace_file: Path,
        run_config: RunConfig,
    ) -> None:
        self._dir = state_dir
        self._chat = chat
        self._run_config = run_config
        # feature: tracing
        provider = TracerProvider()
        provider.add_span_processor(SimpleSpanProcessor(JsonlSpanExporter(trace_file)))
        set_trace_processors([OtelBridge(provider)])  # process-wide, last agent wins
        # end feature

    async def start(
        self, thread_id: str, request: RefundRequest, on_event: OnEvent
    ) -> Outcome:
        desk = Desk(request.customer_id, self._dir)
        async with _policy_server() as policy:
            triage = self._agents(policy)
            result = Runner.run_streamed(
                triage,
                request.message,
                context=desk,
                max_turns=MAX_TURNS,
                run_config=self._run_config,
            )
            return await self._finish(thread_id, desk, result, on_event)

    async def resume(
        self, thread_id: str, approved: bool, on_event: OnEvent
    ) -> Outcome:
        # feature: persistence
        path = self._thread_file(thread_id)
        if not path.exists():
            raise ValueError(f"thread {thread_id} is not awaiting approval")
        saved = json.loads(path.read_text(encoding="utf-8"))
        path.unlink()
        desk = Desk(saved["customer_id"], self._dir)
        async with _policy_server() as policy:
            triage = self._agents(policy)
            state = await RunState.from_json(
                triage, saved["run_state"], context_override=RunContextWrapper(desk)
            )
            # end feature
            # feature: hitl
            for interruption in state.get_interruptions():
                if approved:
                    state.approve(interruption)
                else:
                    state.reject(interruption)
            # end feature
            result = Runner.run_streamed(
                triage,
                state,
                context=desk,
                max_turns=MAX_TURNS,
                run_config=self._run_config,
            )
            return await self._finish(thread_id, desk, result, on_event)

    async def _finish(
        self, thread_id: str, desk: Desk, result: RunResultStreaming, on_event: OnEvent
    ) -> Outcome:
        """Stream the run's events, then pause or report its final output."""
        # feature: streaming
        async for event in result.stream_events():
            if isinstance(event, RunItemStreamEvent) and (text := _describe(event)):
                await on_event(Event(event.item.agent.name, redact_card_numbers(text)))
        # end feature
        # feature: hitl
        if result.interruptions:
            saved = {
                "customer_id": desk.customer_id,
                "run_state": result.to_state().to_json(),
            }
            self._thread_file(thread_id).parent.mkdir(parents=True, exist_ok=True)
            self._thread_file(thread_id).write_text(json.dumps(saved), encoding="utf-8")
            arguments = result.interruptions[0].arguments or "{}"
            return AwaitingApproval(RefundProposal.model_validate_json(arguments))
        # end feature
        return _outcome(result.last_agent.name, str(result.final_output))

    def _agents(self, policy: MCPServerStdio) -> Agent[Desk]:
        """The triage agent, which can hand off to the refund agent."""
        refund = Agent[Desk](
            name="refund",
            instructions=refund_instructions,
            tools=[get_order, remember_preference, issue_refund, submit_result],
            mcp_servers=[policy],
            # DeepSeek ignores output_type's JSON schema, so the answer is a stop
            # tool, and the agent must call a tool every turn until it uses it.
            tool_use_behavior=stop_on_valid_result,
            model_settings=ModelSettings(tool_choice="required"),
            reset_tool_choice=False,
            model=self._chat,
        )
        # feature: multi_agent
        return Agent[Desk](
            name="triage",
            instructions=SYSTEM_PROMPTS["triage"]
            + " When the order exists, always hand off to the refund agent. If it "
            "does not, reply with a one-line reason.",
            tools=[get_order],
            handoffs=[refund],
            model=self._chat,
        )
        # end feature

    def _thread_file(self, thread_id: str) -> Path:
        return self._dir / "threads" / f"{thread_id}.json"


# feature: mcp
def _policy_server() -> MCPServerStdio:
    params = {"command": sys.executable, "args": ["-m", "refund_core.policy_mcp"]}
    return MCPServerStdio(params=params, name="policy", use_structured_content=True)


# end feature


# feature: tools
@function_tool
def get_order(order_id: str) -> dict[str, Any]:
    """Look up an order and its total."""
    order = find_order(order_id)
    return order.model_dump() if order else {"error": "No such order."}


# end feature


# feature: guardrails
@tool_input_guardrail
def refund_limits(data: ToolInputGuardrailData) -> ToolGuardrailFunctionOutput:
    """Reject refunds over the order total, for unknown orders or policies."""
    proposal = RefundProposal.model_validate_json(data.context.tool_arguments or "{}")
    desk: Desk = data.context.context
    if error := refund_error(proposal, desk.ledger.refunded_total(proposal.order_id)):
        return ToolGuardrailFunctionOutput.reject_content(error)
    return ToolGuardrailFunctionOutput.allow()


# end feature


# feature: hitl
@function_tool(needs_approval=True, tool_input_guardrails=[refund_limits])
# end feature
def issue_refund(
    ctx: RunContextWrapper[Desk],
    order_id: str,
    amount_usd: float,
    method: Method,
    policy_id: str,
) -> dict[str, str]:
    """Issue a refund; a human approves it first."""
    proposal = RefundProposal(
        order_id=order_id, amount_usd=amount_usd, method=method, policy_id=policy_id
    )
    return {"refund_id": ctx.context.ledger.refund(proposal)}


# feature: structured_output
@function_tool
def submit_result(ctx: RunContextWrapper[Desk], result: RefundResult) -> str:
    """Finish: submit the refund decision, or a decline_reason if there is none."""
    if error := result_error(result, ctx.context.ledger):
        return f"error: {error}"
    return result.model_dump_json()


def result_error(result: RefundResult, ledger: Ledger) -> str | None:
    """Why the answer can't be accepted yet; forced tool calls invite early answers."""
    if result.decision is None:
        return None if result.decline_reason else "give a decision or a decline_reason"
    if not ledger.issued(result.decision.refund_id):
        return "no such refund_id: call issue_refund and wait for its refund_id"
    return None


def stop_on_valid_result(
    ctx: RunContextWrapper[Desk], results: list[FunctionToolResult]
) -> ToolsToFinalOutputResult:
    """End the run only when submit_result accepted the answer."""
    for result in results:
        if result.tool.name == "submit_result" and str(result.output).startswith("{"):
            return ToolsToFinalOutputResult(
                is_final_output=True, final_output=result.output
            )
    return ToolsToFinalOutputResult(is_final_output=False)


# end feature


# feature: memory
@function_tool
def remember_preference(ctx: RunContextWrapper[Desk], method: Method) -> str:
    """Save how this customer wants refunds paid."""
    path = ctx.context.preference_file
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"method": method}), encoding="utf-8")
    return f"saved {method}"


def refund_instructions(ctx: RunContextWrapper[Desk], agent: Agent[Desk]) -> str:
    """The refund prompt plus this customer's saved preference, if any."""
    path = ctx.context.preference_file
    if not path.exists():
        return SYSTEM_PROMPTS["refund"]
    method = json.loads(path.read_text(encoding="utf-8"))["method"]
    known = f"Known refund preference for this customer: {method}."
    return f"{SYSTEM_PROMPTS['refund']}\n{known}"


# end feature


# feature: tracing
class OtelBridge(TracingProcessor):
    """Re-emit the SDK's agent, model and tool spans as OpenTelemetry spans."""

    def __init__(self, provider: TracerProvider) -> None:
        self._tracer = provider.get_tracer("openai_agents")

    def on_span_end(self, span: Span[Any]) -> None:
        data = span.span_data
        if isinstance(data, AgentSpanData):
            attributes = {OPERATION: "invoke_agent", AGENT_NAME: data.name}
        elif isinstance(data, GenerationSpanData):
            attributes = {OPERATION: "chat"}
        elif isinstance(data, FunctionSpanData):
            attributes = {OPERATION: "execute_tool", "gen_ai.tool.name": data.name}
        else:
            return
        self._tracer.start_span(data.type, attributes=attributes).end()

    def on_trace_start(self, trace: Trace) -> None: ...
    def on_trace_end(self, trace: Trace) -> None: ...
    def on_span_start(self, span: Span[Any]) -> None: ...
    def shutdown(self) -> None: ...
    def force_flush(self) -> None: ...


# end feature


def _describe(event: RunItemStreamEvent) -> str:
    item = event.item
    if isinstance(item, ToolCallItem):
        raw = item.raw_item
        return f"calls {getattr(raw, 'name', '?')}({getattr(raw, 'arguments', '')})"
    if isinstance(item, ToolCallOutputItem):
        return f"tool -> {item.output}"
    if isinstance(item, MessageOutputItem):
        return ItemHelpers.text_message_output(item)
    return event.name.replace("_", " ") if event.name.startswith("handoff") else ""


def _outcome(last_agent: str, output: str) -> Outcome:
    if last_agent == "triage":  # triage answered itself: no such order
        return Declined(redact_card_numbers(output))
    result = RefundResult.model_validate_json(output)
    if result.decision is None:
        return Declined(redact_card_numbers(result.decline_reason or "no decision"))
    summary = redact_card_numbers(result.decision.summary)
    return Completed(result.decision.model_copy(update={"summary": summary}))
