"""Refund desk built with Hugging Face smolagents.

Native pieces: `ToolCallingAgent` with the refund agent as a managed agent of triage,
`@tool` functions, `agent.interrupt()` to stop for approval, `final_answer_checks` to
validate the typed answer, `step_callbacks` for progress and OpenInference tracing.
smolagents is synchronous and keeps memory only in the process, so runs go to a thread
and a paused refund is resumed from a brief we save ourselves.
"""

import asyncio
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from mcp import Client as McpClient
from openinference.instrumentation.smolagents import SmolagentsInstrumentor
from pydantic import BaseModel
from smolagents import (
    ActionStep,
    AgentError,
    MultiStepAgent,
    OpenAIModel,
    Tool,
    ToolCallingAgent,
    tool,
)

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
from refund_core.guardrails import redact_card_numbers, refund_error
from refund_core.orders import Ledger, ledger_path
from refund_core.orders import get_order as find_order
from refund_core.policy_mcp import POLICY_SERVER_PARAMS
from refund_core.routing import provider_routing
from refund_core.tracing import trace_globally_to

OPENROUTER = "https://openrouter.ai/api/v1"
ANSWER_FORMAT = (
    " Finish by calling final_answer with a JSON object: "
    '{"decision": {"order_id", "amount_usd", "method", "policy_id", "refund_id", '
    '"summary"} or null, "decline_reason": string or null}.'
)


class RefundResult(BaseModel):
    decision: RefundDecision | None = None
    decline_reason: str | None = None


@dataclass
class Desk:
    """One run's customer, folder and progress callback, shared by its tools."""

    customer_id: str
    state_dir: Path
    on_event: OnEvent
    loop: asyncio.AbstractEventLoop
    agents: list[MultiStepAgent] = field(default_factory=list)
    proposal: RefundProposal | None = None  # set when a refund waits for a human
    result: RefundResult | None = None  # the refund agent's validated answer

    @property
    def ledger(self) -> Ledger:
        return Ledger(ledger_path(self.state_dir))

    @property
    def preference_file(self) -> Path:
        return self.state_dir / "memory" / f"{self.customer_id}.json"


def build_agent(
    state_dir: Path, model: str, trace_file: Path, api_key: str
) -> "SmolAgent":
    """Create the refund agent; OpenRouter is reached as an OpenAI-compatible API."""
    chat = OpenAIModel(
        model_id=model,
        api_base=OPENROUTER,
        api_key=api_key,
        extra_body={"provider": provider_routing(model)},
    )
    # feature: tracing
    # OpenInference instruments smolagents once, through the global provider.
    trace_globally_to(trace_file)
    instrumentor = SmolagentsInstrumentor()
    if not instrumentor.is_instrumented_by_opentelemetry:
        instrumentor.instrument()
    # end feature
    return SmolAgent(state_dir, chat)


class SmolAgent:
    """Triage manages the refund agent; issue_refund stops both for approval."""

    tool_names = frozenset({"get_order", "remember_preference", "issue_refund"}) | {
        "refund_policy",  # calls the MCP server
    }

    def __init__(self, state_dir: Path, chat: OpenAIModel) -> None:
        self._dir = state_dir
        self._chat = chat

    async def start(
        self, thread_id: str, request: RefundRequest, on_event: OnEvent
    ) -> Outcome:
        desk = Desk(
            request.customer_id, self._dir, on_event, asyncio.get_running_loop()
        )
        refund = self._refund_agent(desk)
        # feature: multi_agent
        triage = ToolCallingAgent(
            tools=[get_order],
            model=self._chat,
            name="triage",
            instructions=SYSTEM_PROMPTS["triage"]
            + " When the order exists, always pass the case to the refund agent. If "
            "it does not, give a one-line reason as your final answer.",
            managed_agents=[refund],
            max_steps=MAX_TURNS,
            step_callbacks=[_progress(desk)],
            verbosity_level=0,
        )
        # end feature
        desk.agents = [triage, refund]
        reply = await _run(desk, triage, request.message)
        # feature: persistence
        if desk.proposal is not None:
            # refund.task carries smolagents' managed-agent report template; save
            # the customer's own words instead.
            self._save(thread_id, desk, f"Customer message: {request.message}")
        # end feature
        return _outcome(desk, reply)

    async def resume(
        self, thread_id: str, approved: bool, on_event: OnEvent
    ) -> Outcome:
        # feature: persistence
        path = self._thread_file(thread_id)
        if not path.exists():
            raise ValueError(f"thread {thread_id} is not awaiting approval")
        saved = json.loads(path.read_text("utf-8"))
        path.unlink()
        loop = asyncio.get_running_loop()
        desk = Desk(saved["customer_id"], self._dir, on_event, loop)
        proposal = RefundProposal.model_validate(saved["proposal"])
        # end feature
        # feature: hitl
        if approved:
            refund_id = desk.ledger.refund(proposal)
            note = f"A human approved it; issue_refund returned refund_id {refund_id}."
        else:
            note = "A human rejected it; no refund was issued."
        # end feature
        # feature: persistence
        task = (
            f"{saved['brief']}\n\nYou already called issue_refund with "
            f"{proposal.model_dump_json()}. {note} Do not call issue_refund again."
        )
        refund = self._refund_agent(desk)
        desk.agents = [refund]
        reply = await _run(desk, refund, task)
        # end feature
        return _outcome(desk, reply)

    def _refund_agent(self, desk: Desk) -> ToolCallingAgent:
        instructions = SYSTEM_PROMPTS["refund"].replace(
            "call decline_refund", "give a decline_reason"
        )
        return ToolCallingAgent(
            tools=[get_order, refund_policy, *_desk_tools(desk)],
            model=self._chat,
            name="refund",
            description="Checks the refund policy and issues the refund. Give it the "
            "order id and the customer's message.",
            instructions=instructions + _known_preference(desk) + ANSWER_FORMAT,
            max_steps=MAX_TURNS,
            step_callbacks=[_progress(desk)],
            # feature: structured_output
            final_answer_checks=[_accept_answer(desk)],
            # end feature
            verbosity_level=0,
        )

    def _save(self, thread_id: str, desk: Desk, brief: str) -> None:
        assert desk.proposal is not None
        saved = {
            "customer_id": desk.customer_id,
            "brief": brief,
            "proposal": desk.proposal.model_dump(),
        }
        path = self._thread_file(thread_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(saved), "utf-8")

    def _thread_file(self, thread_id: str) -> Path:
        return self._dir / "threads" / f"{thread_id}.json"


async def _run(desk: Desk, agent: MultiStepAgent, task: str) -> str:
    """Run the synchronous agent in a thread; an approval stop ends it early."""
    try:
        return str(await asyncio.to_thread(agent.run, task))
    except AgentError:
        if desk.proposal is None:
            raise
        return "waiting for approval"


def _outcome(desk: Desk, reply: str) -> Outcome:
    """Pause for approval, else map the refund agent's answer or triage's reply."""
    # feature: hitl
    if desk.proposal is not None:
        return AwaitingApproval(desk.proposal)
    # end feature
    result = desk.result
    if result is None:
        return Declined(redact_card_numbers(reply))
    if result.decision is None:
        return Declined(redact_card_numbers(result.decline_reason or "no decision"))
    summary = redact_card_numbers(result.decision.summary)
    return Completed(result.decision.model_copy(update={"summary": summary}))


# feature: structured_output
def _accept_answer(desk: Desk) -> Any:
    """A final-answer check: the answer must parse as a RefundResult."""

    def accept_refund_result(answer: Any, memory: Any, agent: Any = None) -> bool:
        text = answer if isinstance(answer, str) else json.dumps(answer)
        desk.result = RefundResult.model_validate_json(text)
        return True

    return accept_refund_result


# end feature


# feature: tools
@tool
def get_order(order_id: str) -> dict[str, object]:
    """Look up an order and its total.

    Args:
        order_id: The order id, such as A-17.
    """
    order = find_order(order_id)
    return order.model_dump() if order else {"error": "No such order."}


# end feature


# feature: mcp
@tool
def refund_policy(reason: str) -> dict[str, Any]:
    """Refund policy (policy_id, rule) for a refund reason.

    Args:
        reason: Either 'damaged' or 'change_of_mind'.
    """
    # smolagents' MCP client (mcpadapt) does not import with mcp v2, so call it here.
    return asyncio.run(_call_policy(reason))


async def _call_policy(reason: str) -> dict[str, Any]:
    async with McpClient(POLICY_SERVER_PARAMS) as client:
        result = await client.call_tool("refund_policy", {"reason": reason})
    return result.structured_content or {"error": "policy lookup failed"}


# end feature


def _desk_tools(desk: Desk) -> list[Tool]:
    """The tools that write this customer's ledger proposal or memory."""

    @tool
    def issue_refund(
        order_id: str, amount_usd: float, refund_method: str, policy_id: str
    ) -> str:
        """Issue a refund; a human approves it first.

        Args:
            order_id: The order to refund.
            amount_usd: The amount to refund.
            refund_method: 'card' or 'store_credit'.
            policy_id: The policy_id returned by refund_policy.
        """
        proposal = RefundProposal.model_validate(
            {
                "order_id": order_id,
                "amount_usd": amount_usd,
                "method": refund_method,
                "policy_id": policy_id,
            }
        )
        # feature: guardrails
        if error := refund_error(proposal, desk.ledger.refunded_total(order_id)):
            return f"error: {error}"
        # end feature
        # feature: hitl
        desk.proposal = proposal
        for agent in desk.agents:  # stop the refund agent and its manager
            agent.interrupt()
        return "Waiting for a human to approve this refund."
        # end feature

    # feature: memory
    @tool
    # A tool argument named `method` clashes with smolagents' own `method` parameter.
    def remember_preference(refund_method: str) -> str:
        """Save how this customer wants refunds paid.

        Args:
            refund_method: 'card' or 'store_credit'.
        """
        desk.preference_file.parent.mkdir(parents=True, exist_ok=True)
        saved = json.dumps({"method": refund_method})
        desk.preference_file.write_text(saved, "utf-8")
        return f"saved {refund_method}"

    # end feature
    return [issue_refund, remember_preference]


# feature: memory
def _known_preference(desk: Desk) -> str:
    if not desk.preference_file.exists():
        return ""
    method = json.loads(desk.preference_file.read_text("utf-8"))["method"]
    return f"\nKnown refund preference for this customer: {method}."


# end feature


# feature: streaming
def _progress(desk: Desk) -> Any:
    """A step callback that reports each step's tool calls and observations."""

    def report(step: Any, agent: MultiStepAgent | None = None) -> None:
        if not isinstance(step, ActionStep):
            return
        name = agent.name if agent and agent.name else "agent"
        lines = [
            f"calls {call.name}({call.arguments})" for call in step.tool_calls or []
        ]
        if step.observations:
            lines.append(f"-> {step.observations.strip()}")
        for line in lines:
            event = Event(name, redact_card_numbers(line))
            asyncio.run_coroutine_threadsafe(_emit(desk, event), desk.loop).result()

    return report


async def _emit(desk: Desk, event: Event) -> None:
    await desk.on_event(event)


# end feature
