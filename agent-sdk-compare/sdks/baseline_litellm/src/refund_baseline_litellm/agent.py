"""Refund desk with no agent SDK: LiteLLM plus a hand-written tool loop."""

import json
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

import litellm
from litellm.types.utils import Choices, ModelResponse
from mcp import Client
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from pydantic import ValidationError
from refund_core.contract import (
    MAX_TURNS,
    SYSTEM_PROMPTS,
    AwaitingApproval,
    Completed,
    Declined,
    Event,
    OnEvent,
    Outcome,
    RefundDecision,
    RefundProposal,
    RefundRequest,
)
from refund_core.guardrails import cap_error, redact_card_numbers
from refund_core.orders import Ledger, get_order, ledger_path
from refund_core.policy_mcp import POLICY_SERVER_PARAMS
from refund_core.tracing import AGENT_NAME, OPERATION, JsonlSpanExporter

type Message = dict[str, Any]
type ChatFn = Callable[[list[Message], list[Message]], Awaitable[Message]]


def _tool(name: str, description: str, properties: dict[str, Any]) -> Message:
    schema = {"type": "object", "properties": properties, "required": list(properties)}
    return {
        "type": "function",
        "function": {"name": name, "description": description, "parameters": schema},
    }


# feature: tools
_METHOD = {"type": "string", "enum": ["card", "store_credit"]}
GET_ORDER = _tool("get_order", "Look up an order.", {"order_id": {"type": "string"}})
HANDOFF = _tool(
    "handoff_to_refund",
    "Hand the case to the refund agent.",
    {"order_id": {"type": "string"}, "reason": {"type": "string"}},
)
DECLINE = _tool("decline_refund", "Decline the refund.", {"reason": {"type": "string"}})
REMEMBER = _tool(
    "remember_preference", "Save how this customer wants refunds.", {"method": _METHOD}
)
ISSUE = _tool(
    "issue_refund",
    "Issue a refund; a human approves it first.",
    {
        "order_id": {"type": "string"},
        "amount_usd": {"type": "number"},
        "method": _METHOD,
        "policy_id": {"type": "string"},
    },
)
SUBMIT = {
    "type": "function",
    "function": {
        "name": "submit_decision",
        "description": "Submit the final refund decision.",
        "parameters": RefundDecision.model_json_schema(),
    },
}
# end feature
TRIAGE_STOPS = {"handoff_to_refund", "decline_refund"}
REFUND_STOPS = {"issue_refund", "decline_refund", "submit_decision"}


def _litellm_chat(model: str, api_key: str) -> ChatFn:
    async def chat(messages: list[Message], tools: list[Message]) -> Message:
        response = await litellm.acompletion(
            model=f"openrouter/{model}",
            messages=messages,
            tools=tools,
            api_key=api_key,
            parallel_tool_calls=False,
        )
        # Without stream=True LiteLLM returns a ModelResponse whose choices are Choices.
        assert isinstance(response, ModelResponse)
        choice = response.choices[0]
        assert isinstance(choice, Choices)
        return choice.message.model_dump(exclude_none=True)

    return chat


def build_agent(
    state_dir: Path,
    model: str,
    trace_file: Path,
    api_key: str,
    chat: ChatFn | None = None,
) -> "BaselineAgent":
    """Create the refund agent; `chat` replaces the model call if given."""
    return BaselineAgent(
        state_dir, model, trace_file, chat or _litellm_chat(model, api_key)
    )


class BaselineAgent:
    """Triage agent -> refund agent, each a hand-written tool loop."""

    tool_names = frozenset(
        {"get_order", "refund_policy", "remember_preference", "issue_refund"}
        | {"decline_refund", "handoff_to_refund", "submit_decision"}
    )

    def __init__(
        self, state_dir: Path, model: str, trace_file: Path, chat: ChatFn
    ) -> None:
        self._dir = state_dir
        self._model = model
        self._chat = chat
        self._ledger = Ledger(ledger_path(state_dir))
        # feature: tracing
        provider = TracerProvider()
        provider.add_span_processor(SimpleSpanProcessor(JsonlSpanExporter(trace_file)))
        self._tracer = provider.get_tracer("baseline_litellm")
        # end feature

    async def start(
        self, thread_id: str, request: RefundRequest, on_event: OnEvent
    ) -> Outcome:
        messages: list[Message] = [
            {"role": "system", "content": SYSTEM_PROMPTS["triage"]},
            {"role": "user", "content": request.message},
        ]
        call = await self._loop(
            "triage",
            messages,
            [GET_ORDER, HANDOFF, DECLINE],
            TRIAGE_STOPS,
            request.customer_id,
            on_event,
        )
        if call["name"] == "decline_refund":
            return Declined(redact_card_numbers(call["args"]["reason"]))
        # feature: multi_agent
        await self._emit(on_event, "triage", f"handing off: {call['args']}")
        state = {
            "customer_id": request.customer_id,
            "pending": None,
            "messages": [
                {"role": "system", "content": self._refund_prompt(request.customer_id)},
                {
                    "role": "user",
                    "content": f"Customer message: {request.message}\nTriage: {json.dumps(call['args'])}",
                },
            ],
        }
        # end feature
        return await self._refund_flow(thread_id, state, on_event)

    async def resume(
        self, thread_id: str, approved: bool, on_event: OnEvent
    ) -> Outcome:
        # feature: persistence
        path = self._thread_path(thread_id)
        state = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        if not state.get("pending"):
            raise ValueError(f"thread {thread_id} is not awaiting approval")
        # end feature
        pending, state["pending"] = state["pending"], None
        # feature: hitl
        if not approved:
            self._save(thread_id, state)
            return Declined("rejected by human")
        refund_id = self._ledger.refund(RefundProposal.model_validate(pending["args"]))
        # end feature
        state["messages"].append(_tool_result(pending["id"], {"refund_id": refund_id}))
        return await self._refund_flow(thread_id, state, on_event)

    async def _refund_flow(
        self, thread_id: str, state: dict[str, Any], on_event: OnEvent
    ) -> Outcome:
        # feature: mcp
        async with Client(POLICY_SERVER_PARAMS) as mcp:
            listed = await mcp.list_tools()
            mcp_tools = [
                _tool_from_mcp(t.name, t.description or "", t.input_schema)
                for t in listed.tools
            ]
            tools = [*mcp_tools, REMEMBER, ISSUE, DECLINE, SUBMIT]
            call = await self._loop(
                "refund",
                state["messages"],
                tools,
                REFUND_STOPS,
                state["customer_id"],
                on_event,
                mcp,
            )
        # end feature
        if call["name"] == "decline_refund":
            return Declined(redact_card_numbers(call["args"]["reason"]))
        # feature: hitl
        if call["name"] == "issue_refund":
            state["pending"] = call
            self._save(thread_id, state)
            return AwaitingApproval(RefundProposal.model_validate(call["args"]))
        # end feature
        # feature: structured_output
        decision = RefundDecision.model_validate(call["args"])
        return Completed(
            decision.model_copy(
                update={"summary": redact_card_numbers(decision.summary)}
            )
        )
        # end feature

    async def _loop(
        self,
        agent: str,
        messages: list[Message],
        tools: list[Message],
        stops: set[str],
        customer_id: str,
        on_event: OnEvent,
        mcp: Client | None = None,
    ) -> dict[str, Any]:
        """Call the model until it picks a stop tool; run every other tool."""
        with self._tracer.start_as_current_span(f"invoke_agent {agent}") as span:
            span.set_attribute(AGENT_NAME, agent)
            for _ in range(MAX_TURNS):
                with self._tracer.start_as_current_span(
                    f"chat {self._model}"
                ) as chat_span:
                    chat_span.set_attributes({OPERATION: "chat", AGENT_NAME: agent})
                    reply = await self._chat(messages, tools)
                messages.append(reply)
                if reply.get("content"):
                    await self._emit(on_event, agent, reply["content"])
                calls = reply.get("tool_calls") or []
                if not calls:
                    messages.append(
                        {
                            "role": "user",
                            "content": "Use one of your tools to continue.",
                        }
                    )
                for raw in calls:
                    call = {
                        "id": raw["id"],
                        "name": raw["function"]["name"],
                        "args": json.loads(raw["function"]["arguments"] or "{}"),
                    }
                    error = self._stop_error(call) if call["name"] in stops else None
                    if call["name"] in stops and error is None:
                        return call
                    with self._tracer.start_as_current_span(
                        f"execute_tool {call['name']}"
                    ) as tool_span:
                        tool_span.set_attributes(
                            {
                                OPERATION: "execute_tool",
                                "gen_ai.tool.name": call["name"],
                            }
                        )
                        result = (
                            {"error": error}
                            if error
                            else await self._run_tool(call, customer_id, mcp)
                        )
                    await self._emit(
                        on_event, agent, f"{call['name']}({call['args']}) -> {result}"
                    )
                    messages.append(_tool_result(call["id"], result))
        raise RuntimeError(f"{agent} agent did not finish within {MAX_TURNS} turns")

    def _stop_error(self, call: dict[str, Any]) -> str | None:
        """Why a stop tool call must go back to the model instead of stopping."""
        args = call["args"]
        # feature: guardrails
        if call["name"] == "issue_refund":
            order = get_order(args.get("order_id", ""))
            if order is None:
                return "Unknown order."
            return cap_error(float(args.get("amount_usd", 0)), order)
        # end feature
        if call["name"] == "submit_decision":
            try:
                RefundDecision.model_validate(args)
            except ValidationError as exc:
                return str(exc)
        return None

    async def _run_tool(
        self, call: dict[str, Any], customer_id: str, mcp: Client | None
    ) -> Any:
        name, args = call["name"], call["args"]
        if name == "get_order":
            order = get_order(args.get("order_id", ""))
            return order.model_dump() if order else {"error": "No such order."}
        if name == "remember_preference":
            # feature: memory
            path = self._dir / "memory" / f"{customer_id}.json"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps({"method": args["method"]}), encoding="utf-8")
            return {"saved": args["method"]}
            # end feature
        if mcp is not None:
            result = await mcp.call_tool(name, args)
            return result.structured_content
        return {"error": f"Unknown tool {name}."}

    def _refund_prompt(self, customer_id: str) -> str:
        # feature: memory
        path = self._dir / "memory" / f"{customer_id}.json"
        if not path.exists():
            return SYSTEM_PROMPTS["refund"]
        method = json.loads(path.read_text(encoding="utf-8"))["method"]
        return f"{SYSTEM_PROMPTS['refund']}\nKnown refund preference for this customer: {method}."
        # end feature

    async def _emit(self, on_event: OnEvent, agent: str, text: str) -> None:
        # feature: streaming
        await on_event(Event(agent, redact_card_numbers(text)))
        # end feature

    def _thread_path(self, thread_id: str) -> Path:
        return self._dir / "threads" / f"{thread_id}.json"

    def _save(self, thread_id: str, state: dict[str, Any]) -> None:
        # feature: persistence
        path = self._thread_path(thread_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(state), encoding="utf-8")
        # end feature


def _tool_result(call_id: str, result: Any) -> Message:
    return {"role": "tool", "tool_call_id": call_id, "content": json.dumps(result)}


def _tool_from_mcp(name: str, description: str, schema: dict[str, Any]) -> Message:
    return {
        "type": "function",
        "function": {"name": name, "description": description, "parameters": schema},
    }
