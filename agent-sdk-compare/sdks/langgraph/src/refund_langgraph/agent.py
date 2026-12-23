"""Refund desk built with LangGraph: two `create_agent` agents in a parent graph.

Native pieces: `interrupt()` for approval, a SQLite checkpointer for resume, a SQLite
store for memory, `response_format` for structured output, `astream` for progress,
LangSmith's OpenTelemetry mode for spans.
"""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated, Any

from langchain.agents import create_agent
from langchain.agents.middleware import ModelRequest, dynamic_prompt
from langchain.agents.structured_output import ToolStrategy
from langchain.tools import ToolRuntime, tool
from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.messages import (
    AIMessage,
    AnyMessage,
    BaseMessage,
    HumanMessage,
    ToolMessage,
)
from langchain_core.runnables import RunnableConfig
from langchain_core.tracers.langchain import LangChainTracer
from langchain_openrouter import ChatOpenRouter
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
from langgraph.graph import END, START, StateGraph, add_messages
from langgraph.graph.state import CompiledStateGraph
from langgraph.runtime import Runtime
from langgraph.store.sqlite.aio import AsyncSqliteStore
from langgraph.types import Command, interrupt
from langsmith import Client
from mcp import Client as McpClient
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
from refund_core.policy_mcp import POLICY_SERVER_PARAMS
from refund_core.routing import provider_routing
from refund_core.tracing import JsonlSpanExporter


@dataclass
class Customer:
    """Run context: who is asking. Tools and the prompt read it."""

    customer_id: str


class TriageResult(BaseModel):
    order_id: str | None
    decline_reason: str | None = None


class RefundResult(BaseModel):
    decision: RefundDecision | None = None
    decline_reason: str | None = None


def build_agent(
    state_dir: Path, model: str, trace_file: Path, api_key: str
) -> "LangGraphAgent":
    """Create the refund agent backed by OpenRouter."""
    return LangGraphAgent(
        state_dir,
        ChatOpenRouter(
            model=model, api_key=api_key, openrouter_provider=provider_routing(model)
        ),
        trace_file,
    )


class LangGraphAgent:
    """Parent graph: triage agent -> refund agent, checkpointed per thread."""

    # refund_policy is served by the MCP server; decline is a structured output.
    tool_names = frozenset({"get_order", "remember_preference", "issue_refund"}) | {
        "refund_policy"
    }

    def __init__(self, state_dir: Path, chat: ChatOpenRouter, trace_file: Path) -> None:
        self._dir = state_dir
        self._chat = chat
        self._ledger = Ledger(ledger_path(state_dir))
        # feature: tracing
        provider = TracerProvider()
        provider.add_span_processor(SimpleSpanProcessor(JsonlSpanExporter(trace_file)))
        self._tracing = Client(
            tracing_mode="otel", otel_tracer_provider=provider, api_key="unused"
        )
        # end feature

    async def start(
        self, thread_id: str, request: RefundRequest, on_event: OnEvent
    ) -> Outcome:
        message = {"role": "user", "content": request.message}
        return await self._drive(
            thread_id, {"messages": [message]}, on_event, request.customer_id
        )

    async def resume(
        self, thread_id: str, approved: bool, on_event: OnEvent
    ) -> Outcome:
        async with self._graph() as graph:
            snapshot = await graph.aget_state(_config(thread_id), subgraphs=True)
        if not _interrupts(snapshot):
            raise ValueError(f"thread {thread_id} is not awaiting approval")
        customer_id = snapshot.values["customer_id"]
        # feature: hitl
        return await self._drive(
            thread_id, Command(resume=approved), on_event, customer_id
        )
        # end feature

    async def _drive(
        self, thread_id: str, graph_input: Any, on_event: OnEvent, customer_id: str
    ) -> Outcome:
        """Stream the graph until it pauses or ends, then read the outcome."""
        config = _config(thread_id, [LangChainTracer(client=self._tracing)])
        async with self._graph() as graph:
            # feature: streaming
            stream = graph.astream(
                _with_customer(graph_input, customer_id),
                config,
                context=Customer(customer_id),
                stream_mode="updates",
                subgraphs=True,
            )
            async for chunk in stream:
                for agent, text in _describe(chunk):
                    await on_event(Event(agent, redact_card_numbers(text)))
            # end feature
            snapshot = await graph.aget_state(_config(thread_id), subgraphs=True)
        self._tracing.flush()
        return _outcome(snapshot)

    @asynccontextmanager
    async def _graph(self) -> AsyncGenerator["DeskGraph"]:
        """The compiled parent graph with its checkpointer and memory store open."""
        self._dir.mkdir(parents=True, exist_ok=True)
        # feature: persistence
        async with (
            AsyncSqliteSaver.from_conn_string(str(self._dir / "threads.db")) as saver,
            # end feature
            # feature: memory
            AsyncSqliteStore.from_conn_string(str(self._dir / "memory.db")) as store,
            # end feature
        ):
            await store.setup()
            yield self._build(saver, store)

    def _build(self, saver: AsyncSqliteSaver, store: AsyncSqliteStore) -> "DeskGraph":
        # feature: multi_agent
        triage = create_agent(
            self._chat,
            tools=[get_order],
            system_prompt=SYSTEM_PROMPTS["triage"]
            + " Reply with order_id, or a decline_reason if there is no such order.",
            response_format=ToolStrategy(TriageResult),
            name="triage",
        )
        # end feature
        refund = create_agent(
            self._chat,
            tools=[
                get_order,
                refund_policy,
                remember_preference,
                self._issue_refund_tool(),
            ],
            middleware=[refund_prompt],
            context_schema=Customer,
            response_format=ToolStrategy(RefundResult),
            name="refund",
        )

        # feature: multi_agent
        async def hand_off(
            state: DeskState, runtime: Runtime[Customer]
        ) -> dict[str, Any]:
            """Start the refund agent on a clean brief, not triage's transcript."""
            brief = f"Customer message: {state.messages[0].content}\n" + (
                f"Triage found order {state.structured_response.order_id}."
            )
            result = await refund.ainvoke(
                {"messages": [HumanMessage(brief)]}, context=runtime.context
            )
            return {"structured_response": result["structured_response"]}

        builder = StateGraph(DeskState, context_schema=Customer)
        builder.add_node("triage", triage)
        builder.add_node("refund", hand_off)
        builder.add_edge(START, "triage")
        builder.add_conditional_edges("triage", _after_triage, ["refund", END])
        builder.add_edge("refund", END)
        # end feature
        return builder.compile(checkpointer=saver, store=store).with_config(
            recursion_limit=MAX_TURNS * 4
        )

    def _issue_refund_tool(self) -> Any:
        ledger = self._ledger

        @tool
        def issue_refund(
            order_id: str, amount_usd: float, method: Method, policy_id: str
        ) -> dict[str, str]:
            """Issue a refund; a human approves it first."""
            proposal = RefundProposal(
                order_id=order_id,
                amount_usd=amount_usd,
                method=method,
                policy_id=policy_id,
            )
            # feature: guardrails
            if error := refund_error(proposal, ledger.refunded_total(order_id)):
                return {"error": error}
            # end feature
            # feature: hitl
            if not interrupt(proposal.model_dump()):
                return {"error": "The human approver rejected this refund. Decline it."}
            # end feature
            return {"refund_id": ledger.refund(proposal)}

        return issue_refund


class DeskState(BaseModel):
    """Parent graph state; the two agents share `messages` and `structured_response`."""

    messages: Annotated[list[AnyMessage], add_messages]
    structured_response: Any = None
    customer_id: str


type DeskGraph = CompiledStateGraph[DeskState, Customer, DeskState, DeskState]


# feature: tools
@tool
def get_order(order_id: str) -> dict[str, Any]:
    """Look up an order and its total."""
    order = find_order(order_id)
    return order.model_dump() if order else {"error": "No such order."}


# end feature


# feature: mcp
@tool
async def refund_policy(reason: str) -> dict[str, Any]:
    """Refund policy (policy_id, rule) for 'damaged' or 'change_of_mind'."""
    # langchain-mcp-adapters 0.3.1 does not import with mcp v2, so call the server here.
    async with McpClient(POLICY_SERVER_PARAMS) as client:
        result = await client.call_tool("refund_policy", {"reason": reason})
    return result.structured_content or {"error": "policy lookup failed"}


# end feature


# feature: memory
@tool
async def remember_preference(method: Method, runtime: ToolRuntime[Customer]) -> str:
    """Save how this customer wants refunds paid."""
    assert runtime.store is not None  # the graph is always compiled with a store
    await runtime.store.aput(
        ("preferences",), runtime.context.customer_id, {"method": method}
    )
    return f"saved {method}"


@dynamic_prompt
async def refund_prompt(request: ModelRequest[Customer]) -> str:
    """The refund prompt plus this customer's saved preference, if any."""
    store, customer = request.runtime.store, request.runtime.context
    item = await store.aget(("preferences",), customer.customer_id) if store else None
    if item is None:
        return SYSTEM_PROMPTS["refund"]
    known = f"Known refund preference for this customer: {item.value['method']}."
    return f"{SYSTEM_PROMPTS['refund']}\n{known}"


# end feature


def _after_triage(state: DeskState) -> str:
    triage: TriageResult = state.structured_response
    return END if triage.decline_reason else "refund"


def _outcome(snapshot: Any) -> Outcome:
    """Map the graph's final state (or its pending interrupt) to an Outcome."""
    if interrupts := _interrupts(snapshot):
        return AwaitingApproval(RefundProposal.model_validate(interrupts[0].value))
    result = snapshot.values["structured_response"]
    if result.decline_reason or getattr(result, "decision", None) is None:
        return Declined(redact_card_numbers(result.decline_reason or "no decision"))
    # feature: structured_output
    decision: RefundDecision = result.decision
    summary = redact_card_numbers(decision.summary)
    return Completed(decision.model_copy(update={"summary": summary}))
    # end feature


def _interrupts(snapshot: Any) -> list[Any]:
    """Pending interrupts of the parent graph or any subgraph."""
    found = list(snapshot.interrupts)
    for task in snapshot.tasks:
        found += list(task.interrupts)
    return found


def _describe(chunk: Any) -> list[tuple[str, str]]:
    """Readable progress lines from one streamed graph update."""
    # With subgraphs=True and stream_mode="updates" each chunk is (namespace, update).
    namespace, update = chunk
    if not namespace:  # parent-graph updates repeat what the agents already streamed
        return []
    agent = namespace[0].split(":")[0]
    lines: list[tuple[str, str]] = []
    for node_update in update.values():
        messages = (
            node_update.get("messages", []) if isinstance(node_update, dict) else []
        )
        lines += [(agent, text) for message in messages if (text := _text(message))]
    return lines


def _text(message: BaseMessage) -> str:
    if isinstance(message, ToolMessage):
        return f"{message.name} -> {message.content}"
    if isinstance(message, AIMessage) and message.tool_calls:
        return ", ".join(
            f"calls {call['name']}({call['args']})" for call in message.tool_calls
        )
    return str(message.content) if isinstance(message, AIMessage) else ""


def _with_customer(graph_input: Any, customer_id: str) -> Any:
    return (
        graph_input
        if isinstance(graph_input, Command)
        else graph_input | {"customer_id": customer_id}
    )


def _config(
    thread_id: str, callbacks: list[BaseCallbackHandler] | None = None
) -> RunnableConfig:
    return RunnableConfig(configurable={"thread_id": thread_id}, callbacks=callbacks)
