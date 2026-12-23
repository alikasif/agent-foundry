"""Refund desk with no agent SDK: LiteLLM plus a hand-written tool loop.

This is the control for the comparison. Everything an SDK would provide (the tool
loop, handoff, approval pause, thread state, memory, MCP bridge, spans) is written
by hand here, so its size shows what an SDK saves.
"""

import json
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import litellm
from litellm.types.utils import Choices, ModelResponse
from mcp import Client
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from pydantic import BaseModel, ValidationError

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
from refund_core.orders import Ledger, get_order, ledger_path
from refund_core.policy_mcp import POLICY_SERVER_PARAMS
from refund_core.routing import provider_routing
from refund_core.tracing import AGENT_NAME, OPERATION, JsonlSpanExporter

type Message = dict[str, Any]
type ChatFn = Callable[[list[Message], list[Message]], Awaitable[Message]]


def _tool(name: str, description: str, parameters: dict[str, Any]) -> Message:
    """An OpenAI-format tool definition."""
    function = {"name": name, "description": description, "parameters": parameters}
    return {"type": "function", "function": function}


def _params(**properties: dict[str, Any]) -> dict[str, Any]:
    return {"type": "object", "properties": properties, "required": list(properties)}


# feature: tools
_TEXT = {"type": "string"}
_METHOD = {"type": "string", "enum": ["card", "store_credit"]}
GET_ORDER = _tool("get_order", "Look up an order.", _params(order_id=_TEXT))
HANDOFF = _tool(
    "handoff_to_refund",
    "Hand the case to the refund agent.",
    _params(order_id=_TEXT, reason=_TEXT),
)
DECLINE = _tool("decline_refund", "Decline the refund.", _params(reason=_TEXT))
REMEMBER = _tool(
    "remember_preference",
    "Save how this customer wants refunds paid.",
    _params(method=_METHOD),
)
ISSUE = _tool(
    "issue_refund",
    "Issue a refund; a human approves it first.",
    _params(
        order_id=_TEXT, amount_usd={"type": "number"}, method=_METHOD, policy_id=_TEXT
    ),
)
SUBMIT = _tool(
    "submit_decision",
    "Submit the final refund decision.",
    RefundDecision.model_json_schema(),
)
# end feature
TRIAGE_TOOLS = [GET_ORDER, HANDOFF, DECLINE]
REFUND_TOOLS = [
    GET_ORDER,
    REMEMBER,
    ISSUE,
    DECLINE,
    SUBMIT,
]  # plus the MCP server's tools
TRIAGE_STOPS = frozenset({"handoff_to_refund", "decline_refund"})
REFUND_STOPS = frozenset({"issue_refund", "decline_refund", "submit_decision"})


class ToolCall(BaseModel):
    id: str
    name: str
    args: dict[str, Any]


class ThreadState(BaseModel):
    """Everything needed to resume a paused refund, saved as JSON."""

    customer_id: str
    messages: list[Message]
    pending: ToolCall | None = None


@dataclass
class AgentRun:
    """One agent's turn-taking: its name, conversation, tools and when to stop."""

    name: str
    messages: list[Message]
    tools: list[Message]
    stops: frozenset[str]
    customer_id: str
    on_event: OnEvent
    mcp: Client | None = field(default=None)


def build_agent(
    state_dir: Path,
    model: str,
    trace_file: Path,
    api_key: str,
    chat: ChatFn | None = None,
) -> "BaselineAgent":
    """Create the refund agent; `chat` replaces the LiteLLM call if given."""
    return BaselineAgent(
        state_dir, model, trace_file, chat or _litellm_chat(model, api_key)
    )


def _litellm_chat(model: str, api_key: str) -> ChatFn:
    async def chat(messages: list[Message], tools: list[Message]) -> Message:
        response = await litellm.acompletion(
            model=f"openrouter/{model}",
            messages=messages,
            tools=tools,
            api_key=api_key,
            parallel_tool_calls=False,
            extra_body={"provider": provider_routing(model)},
        )
        # Without stream=True LiteLLM returns a ModelResponse of Choices.
        assert isinstance(response, ModelResponse)
        choice = response.choices[0]
        assert isinstance(choice, Choices)
        return choice.message.model_dump(exclude_none=True)

    return chat


class BaselineAgent:
    """Triage agent hands off to a refund agent; each is a hand-written loop."""

    # refund_policy is not defined here: it is listed from the MCP server at run time.
    tool_names = frozenset(
        {t["function"]["name"] for t in TRIAGE_TOOLS + REFUND_TOOLS} | {"refund_policy"}
    )

    def __init__(
        self, state_dir: Path, model: str, trace_file: Path, chat: ChatFn
    ) -> None:
        self._threads = state_dir / "threads"
        self._preferences = PreferenceStore(state_dir / "memory")
        self._ledger = Ledger(ledger_path(state_dir))
        self._model = model
        self._chat = chat
        # feature: tracing
        provider = TracerProvider()
        provider.add_span_processor(SimpleSpanProcessor(JsonlSpanExporter(trace_file)))
        self._tracer = provider.get_tracer("baseline_litellm")
        # end feature

    async def start(
        self, thread_id: str, request: RefundRequest, on_event: OnEvent
    ) -> Outcome:
        triage = AgentRun(
            name="triage",
            messages=_conversation(SYSTEM_PROMPTS["triage"], request.message),
            tools=TRIAGE_TOOLS,
            stops=TRIAGE_STOPS,
            customer_id=request.customer_id,
            on_event=on_event,
        )
        call = await self._run_agent(triage)
        if call.name == "decline_refund":
            return Declined(redact_card_numbers(call.args["reason"]))
        # feature: multi_agent
        await _emit(on_event, "triage", f"handing off to refund: {call.args}")
        brief = f"Customer message: {request.message}\nTriage: {json.dumps(call.args)}"
        state = ThreadState(
            customer_id=request.customer_id,
            messages=_conversation(self._refund_prompt(request.customer_id), brief),
        )
        # end feature
        return await self._refund(thread_id, state, on_event)

    async def resume(
        self, thread_id: str, approved: bool, on_event: OnEvent
    ) -> Outcome:
        state = self._load(thread_id)
        pending = state.pending if state else None
        if state is None or pending is None:
            raise ValueError(f"thread {thread_id} is not awaiting approval")
        state.pending = None
        # Saved before the ledger write, so a retried resume cannot refund twice.
        self._save(thread_id, state)
        # feature: hitl
        if not approved:
            return Declined("rejected by human")
        refund_id = self._ledger.refund(RefundProposal.model_validate(pending.args))
        # end feature
        state.messages.append(_tool_result(pending.id, {"refund_id": refund_id}))
        return await self._refund(thread_id, state, on_event)

    async def _refund(
        self, thread_id: str, state: ThreadState, on_event: OnEvent
    ) -> Outcome:
        """Run the refund agent until it declines, needs approval, or decides."""
        # feature: mcp
        async with Client(POLICY_SERVER_PARAMS) as mcp:
            listed = await mcp.list_tools()
            mcp_tools = [
                _tool(t.name, t.description or "", t.input_schema) for t in listed.tools
            ]
            # end feature
            refund = AgentRun(
                name="refund",
                messages=state.messages,
                tools=mcp_tools + REFUND_TOOLS,
                stops=REFUND_STOPS,
                customer_id=state.customer_id,
                on_event=on_event,
                mcp=mcp,
            )
            call = await self._run_agent(refund)
        if call.name == "decline_refund":
            return Declined(redact_card_numbers(call.args["reason"]))
        # feature: hitl
        if call.name == "issue_refund":
            state.pending = call
            self._save(thread_id, state)
            return AwaitingApproval(RefundProposal.model_validate(call.args))
        # end feature
        # feature: structured_output
        decision = RefundDecision.model_validate(call.args)
        summary = redact_card_numbers(decision.summary)
        return Completed(decision.model_copy(update={"summary": summary}))
        # end feature

    async def _run_agent(self, run: AgentRun) -> ToolCall:
        """Ask the model and run its tools until it calls an allowed stop tool."""
        with self._tracer.start_as_current_span(f"invoke_agent {run.name}") as span:
            span.set_attribute(AGENT_NAME, run.name)
            for _ in range(MAX_TURNS):
                reply = await self._ask_model(run)
                calls = [_parse_call(raw) for raw in reply.get("tool_calls") or []]
                if not calls:
                    run.messages.append(_user("Use one of your tools to continue."))
                for call in calls:
                    blocked = self._blocked(call) if call.name in run.stops else None
                    if call.name in run.stops and blocked is None:
                        return call
                    result = (
                        {"error": blocked} if blocked else await self._run(call, run)
                    )
                    await _emit(run.on_event, run.name, f"{call.name} -> {result}")
                    run.messages.append(_tool_result(call.id, result))
        raise RuntimeError(f"{run.name} agent did not finish in {MAX_TURNS} turns")

    async def _ask_model(self, run: AgentRun) -> Message:
        with self._tracer.start_as_current_span(f"chat {self._model}") as span:
            span.set_attributes({OPERATION: "chat", AGENT_NAME: run.name})
            reply = await self._chat(run.messages, run.tools)
        run.messages.append(reply)
        if reply.get("content"):
            await _emit(run.on_event, run.name, reply["content"])
        return reply

    def _blocked(self, call: ToolCall) -> str | None:
        """Why a stop-tool call goes back to the model instead of stopping."""
        # feature: guardrails
        schema = {"issue_refund": RefundProposal, "submit_decision": RefundDecision}
        try:
            parsed = schema[call.name].model_validate(call.args)
        except KeyError:
            return None
        except ValidationError as exc:
            return str(exc)
        if isinstance(parsed, RefundProposal):
            return refund_error(parsed, self._ledger.refunded_total(parsed.order_id))
        # end feature
        return None

    async def _run(self, call: ToolCall, run: AgentRun) -> Any:
        """Execute one non-stop tool."""
        with self._tracer.start_as_current_span(f"execute_tool {call.name}") as span:
            span.set_attributes(
                {OPERATION: "execute_tool", "gen_ai.tool.name": call.name}
            )
            if call.name == "get_order":
                order = get_order(call.args.get("order_id", ""))
                return order.model_dump() if order else {"error": "No such order."}
            if call.name == "remember_preference":
                self._preferences.remember(run.customer_id, call.args["method"])
                return {"saved": call.args["method"]}
            if run.mcp is None:
                return {"error": f"Unknown tool {call.name}."}
            return (await run.mcp.call_tool(call.name, call.args)).structured_content

    def _refund_prompt(self, customer_id: str) -> str:
        # feature: memory
        method = self._preferences.recall(customer_id)
        if method is None:
            return SYSTEM_PROMPTS["refund"]
        known = f"Known refund preference for this customer: {method}."
        return f"{SYSTEM_PROMPTS['refund']}\n{known}"
        # end feature

    # feature: persistence
    def _save(self, thread_id: str, state: ThreadState) -> None:
        self._threads.mkdir(parents=True, exist_ok=True)
        path = self._threads / f"{thread_id}.json"
        path.write_text(state.model_dump_json(), encoding="utf-8")

    def _load(self, thread_id: str) -> ThreadState | None:
        path = self._threads / f"{thread_id}.json"
        if not path.exists():
            return None
        return ThreadState.model_validate_json(path.read_text(encoding="utf-8"))

    # end feature


# feature: memory
class PreferenceStore:
    """How each customer wants refunds paid, one small JSON file per customer."""

    def __init__(self, root: Path) -> None:
        self._root = root

    def remember(self, customer_id: str, method: Method) -> None:
        self._root.mkdir(parents=True, exist_ok=True)
        path = self._root / f"{customer_id}.json"
        path.write_text(json.dumps({"method": method}), encoding="utf-8")

    def recall(self, customer_id: str) -> str | None:
        path = self._root / f"{customer_id}.json"
        if not path.exists():
            return None
        return json.loads(path.read_text(encoding="utf-8"))["method"]


# end feature


# feature: streaming
async def _emit(on_event: OnEvent, agent: str, text: str) -> None:
    await on_event(Event(agent, redact_card_numbers(text)))


# end feature


def _conversation(system: str, user: str) -> list[Message]:
    return [{"role": "system", "content": system}, _user(user)]


def _user(text: str) -> Message:
    return {"role": "user", "content": text}


def _parse_call(raw: Message) -> ToolCall:
    function = raw["function"]
    args = json.loads(function["arguments"] or "{}")
    return ToolCall(id=raw["id"], name=function["name"], args=args)


def _tool_result(call_id: str, result: Any) -> Message:
    return {"role": "tool", "tool_call_id": call_id, "content": json.dumps(result)}
