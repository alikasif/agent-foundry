"""The interface every SDK's refund agent implements, and the prompts they share."""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Literal, Protocol

from pydantic import BaseModel

type Method = Literal["card", "store_credit"]

MAX_TURNS = 12


class RefundRequest(BaseModel):
    """A customer message asking for a refund."""

    customer_id: str
    message: str


class RefundProposal(BaseModel):
    """The refund the agent wants to issue; a human approves it first."""

    order_id: str
    amount_usd: float
    method: Method
    policy_id: str


class RefundDecision(BaseModel):
    """The structured final answer of a completed refund."""

    order_id: str
    amount_usd: float
    method: Method
    policy_id: str
    refund_id: str
    summary: str


@dataclass(frozen=True)
class Event:
    """A progress update streamed while the agent works."""

    agent: str
    message: str


type OnEvent = Callable[[Event], Awaitable[None]]


@dataclass(frozen=True)
class AwaitingApproval:
    proposal: RefundProposal


@dataclass(frozen=True)
class Completed:
    decision: RefundDecision


@dataclass(frozen=True)
class Declined:
    reason: str


type Outcome = AwaitingApproval | Completed | Declined


class RefundAgent(Protocol):
    """What each SDK's `build_agent` returns."""

    async def start(
        self, thread_id: str, request: RefundRequest, on_event: OnEvent
    ) -> Outcome:
        """Run until the refund needs approval, is declined, or completes."""
        ...

    async def resume(
        self, thread_id: str, approved: bool, on_event: OnEvent
    ) -> Outcome:
        """Continue a paused thread after the human's decision."""
        ...


SYSTEM_PROMPTS: dict[str, str] = {
    "triage": (
        "You are the triage agent of an online shop's refund desk. "
        "Find the order the customer means with get_order. If it does not exist, "
        "decline politely. Otherwise hand the case to the refund agent, passing the "
        "order and the customer's reason. Never repeat card numbers."
    ),
    "refund": (
        "You are the refund agent. Check the order and its total with get_order, "
        "and look up the refund policy for the customer's reason with "
        "refund_policy. If the customer states a lasting preference for "
        "how refunds are paid (card or store credit), first save it with "
        "remember_preference. Use the known preference if there is one, otherwise "
        "refund to card. Then call issue_refund exactly once with the order id, "
        "amount, method and the policy_id returned by refund_policy; never refund "
        "more than the order total. Once issue_refund returns a refund_id, the "
        "refund is done: report the decision and do not call it again. If the "
        "policy does not allow a refund, decline it and give the reason. Never "
        "repeat card numbers."
    ),
}
