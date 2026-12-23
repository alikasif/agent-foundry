"""Refund desk built with Google ADK (v2).

Native pieces: `sub_agents` transfer, `tool_context.request_confirmation` for approval,
a SQLite `DatabaseSessionService` (threads) with `user:` state (memory), `McpToolset`,
`output_schema`, `run_async` events, built-in OpenTelemetry spans.
"""

import sys
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

from google.adk.agents import LlmAgent
from google.adk.events import Event as AdkEvent
from google.adk.models.lite_llm import LiteLlm
from google.adk.runners import Runner
from google.adk.sessions import DatabaseSessionService, Session
from google.adk.tools import ToolContext
from google.adk.tools.mcp_tool import McpToolset, StdioConnectionParams
from google.genai import types
from mcp import StdioServerParameters
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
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
from refund_core.tracing import JsonlSpanExporter

APP = "refund_desk"
CONFIRMATION_CALL = "adk_request_confirmation"
# feature: memory
REFUND_INSTRUCTION = (
    SYSTEM_PROMPTS["refund"]
    + "\nKnown refund preference for this customer: {user:refund_method?}"
)
# end feature


class RefundResult(BaseModel):
    """Final output of the refund agent: a decision, or why there is none."""

    decision: RefundDecision | None = None
    decline_reason: str | None = None


def build_agent(
    state_dir: Path, model: str, trace_file: Path, api_key: str
) -> "AdkAgent":
    """Create the refund agent; ADK reaches OpenRouter through LiteLLM."""
    chat = LiteLlm(
        model=f"openrouter/{model}",
        api_key=api_key,
        extra_body={"provider": provider_routing(model)},
    )
    # feature: tracing
    _TRACE_FILE.retarget(trace_file)
    # end feature
    return AdkAgent(state_dir, chat)


class AdkAgent:
    """Triage agent transfers to its refund sub-agent; sessions live in SQLite."""

    tool_names = frozenset({"get_order", "remember_preference", "issue_refund"}) | {
        "refund_policy"  # from the MCP server; declining is part of the output schema
    }

    def __init__(self, state_dir: Path, chat: LiteLlm) -> None:
        self._dir = state_dir
        self._chat = chat

    async def start(
        self, thread_id: str, request: RefundRequest, on_event: OnEvent
    ) -> Outcome:
        message = types.Content(role="user", parts=[types.Part(text=request.message)])
        return await self._run(thread_id, request.customer_id, message, on_event)

    async def resume(
        self, thread_id: str, approved: bool, on_event: OnEvent
    ) -> Outcome:
        # feature: persistence
        async with self._sessions() as sessions:
            session = await _find_session(sessions, thread_id)
        pending = _pending_confirmation(session.events) if session else None
        if session is None or pending is None:
            raise ValueError(f"thread {thread_id} is not awaiting approval")
        # end feature
        # feature: hitl
        answer = types.FunctionResponse(
            id=pending.id, name=CONFIRMATION_CALL, response={"confirmed": approved}
        )
        # end feature
        message = types.Content(
            role="user", parts=[types.Part(function_response=answer)]
        )
        return await self._run(thread_id, session.user_id, message, on_event)

    async def _run(
        self,
        thread_id: str,
        customer_id: str,
        message: types.Content,
        on_event: OnEvent,
    ) -> Outcome:
        """Run until the agents pause for approval or finish, then map the result."""
        async with self._sessions() as sessions:
            if await _find_session(sessions, thread_id) is None:
                await sessions.create_session(
                    app_name=APP, user_id=customer_id, session_id=thread_id
                )
            runner = Runner(
                app_name=APP, agent=self._agents(), session_service=sessions
            )
            # feature: streaming
            async for event in runner.run_async(
                user_id=customer_id, session_id=thread_id, new_message=message
            ):
                for text in _describe(event):
                    await on_event(Event(event.author, redact_card_numbers(text)))
            # end feature
            session = await _find_session(sessions, thread_id)
        assert session is not None  # created above
        return _outcome(session)

    def _sessions(self) -> DatabaseSessionService:
        self._dir.mkdir(parents=True, exist_ok=True)
        return DatabaseSessionService(
            f"sqlite+aiosqlite:///{self._dir / 'sessions.db'}"
        )

    def _agents(self) -> LlmAgent:
        # feature: multi_agent
        refund = LlmAgent(
            name="refund",
            model=self._chat,
            instruction=REFUND_INSTRUCTION,
            tools=[
                get_order,
                _policy_server(),
                remember_preference,
                _issue_refund(Ledger(ledger_path(self._dir))),
            ],
            output_schema=RefundResult,
            output_key="refund_result",
        )
        return LlmAgent(
            name="triage",
            model=self._chat,
            instruction=SYSTEM_PROMPTS["triage"]
            + " When the order exists, transfer to the refund agent. If it does not,"
            " reply with a one-line reason.",
            tools=[get_order],
            sub_agents=[refund],
        )
        # end feature


# feature: mcp
def _policy_server() -> McpToolset:
    server = StdioServerParameters(
        command=sys.executable, args=["-m", "refund_core.policy_mcp"]
    )
    return McpToolset(connection_params=StdioConnectionParams(server_params=server))


# end feature


# feature: tools
def get_order(order_id: str) -> dict[str, Any]:
    """Look up an order and its total."""
    order = find_order(order_id)
    return order.model_dump() if order else {"error": "No such order."}


# end feature


def _issue_refund(ledger: Ledger) -> Callable[..., dict[str, str]]:
    def issue_refund(
        order_id: str,
        amount_usd: float,
        method: Method,
        policy_id: str,
        tool_context: ToolContext,
    ) -> dict[str, str]:
        """Issue a refund; a human approves it first."""
        proposal = RefundProposal(
            order_id=order_id, amount_usd=amount_usd, method=method, policy_id=policy_id
        )
        # feature: guardrails
        if error := refund_error(proposal, ledger.refunded_total(order_id)):
            return {"error": error}
        # end feature
        # feature: hitl
        confirmation = tool_context.tool_confirmation
        if confirmation is None:
            tool_context.request_confirmation(
                hint="Approve this refund?", payload=proposal.model_dump()
            )
            return {"status": "waiting for human approval"}
        if not confirmation.confirmed:
            return {"error": "The human approver rejected this refund. Decline it."}
        # end feature
        return {"refund_id": ledger.refund(proposal)}

    return issue_refund


# feature: memory
def remember_preference(method: Method, tool_context: ToolContext) -> str:
    """Save how this customer wants refunds paid (kept across sessions)."""
    tool_context.state["user:refund_method"] = method
    return f"saved {method}"


# end feature


async def _find_session(
    sessions: DatabaseSessionService, thread_id: str
) -> Session | None:
    """The session for this thread, whichever customer it belongs to."""
    listed = await sessions.list_sessions(app_name=APP)
    match = next((s for s in listed.sessions if s.id == thread_id), None)
    if match is None:
        return None
    return await sessions.get_session(
        app_name=APP, user_id=match.user_id, session_id=thread_id
    )


def _pending_confirmation(events: Sequence[AdkEvent]) -> types.FunctionCall | None:
    """The last approval request that has no answer yet."""
    answered = {
        response.id
        for event in events
        for response in event.get_function_responses()
        if response.name == CONFIRMATION_CALL
    }
    calls = [
        call
        for event in events
        for call in event.get_function_calls()
        if call.name == CONFIRMATION_CALL and call.id not in answered
    ]
    return calls[-1] if calls else None


def _outcome(session: Session) -> Outcome:
    if pending := _pending_confirmation(session.events):
        args = pending.args or {}
        payload = args["toolConfirmation"]["payload"]
        return AwaitingApproval(RefundProposal.model_validate(payload))
    stored = session.state.get("refund_result")
    if stored is None:  # triage answered itself: no such order
        return Declined(redact_card_numbers(_last_text(session.events)))
    # feature: structured_output
    result = RefundResult.model_validate(stored)
    # end feature
    if result.decision is None:
        return Declined(redact_card_numbers(result.decline_reason or "no decision"))
    summary = redact_card_numbers(result.decision.summary)
    return Completed(result.decision.model_copy(update={"summary": summary}))


def _describe(event: AdkEvent) -> list[str]:
    lines = [f"calls {call.name}({call.args})" for call in event.get_function_calls()]
    lines += [f"{r.name} -> {r.response}" for r in event.get_function_responses()]
    parts = event.content.parts if event.content and event.content.parts else []
    lines += [part.text for part in parts if part.text]
    return lines


def _last_text(events: Sequence[AdkEvent]) -> str:
    texts = [line for event in events for line in _describe(event)]
    return texts[-1] if texts else "no reply"


# feature: tracing
class _RetargetableExporter(JsonlSpanExporter):
    """ADK traces through the process-wide tracer provider, which can be set once,
    so one exporter is installed and pointed at each new agent's trace file."""

    def __init__(self) -> None:
        super().__init__(Path("unused.jsonl"))

    def retarget(self, path: Path) -> None:
        self._path = path


_TRACE_FILE = _RetargetableExporter()
_provider = TracerProvider()
_provider.add_span_processor(SimpleSpanProcessor(_TRACE_FILE))
trace.set_tracer_provider(_provider)
# end feature
