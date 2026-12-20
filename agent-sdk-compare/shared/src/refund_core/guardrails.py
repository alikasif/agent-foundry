"""Checks every SDK wires in its own way: refund limits and card redaction."""

import re

from refund_core.contract import RefundProposal
from refund_core.orders import get_order
from refund_core.policies import POLICY_IDS

_CARD_NUMBER = re.compile(r"\b\d(?:[ -]?\d){12,18}\b")


def refund_error(proposal: RefundProposal, already_refunded_usd: float) -> str | None:
    """Why this refund must not be issued, or None when it may."""
    order = get_order(proposal.order_id)
    if order is None:
        return f"Unknown order {proposal.order_id}."
    if proposal.policy_id not in POLICY_IDS:
        return f"Unknown policy id; use one of {sorted(POLICY_IDS)} from refund_policy."
    if proposal.amount_usd <= 0:
        return "Refund amount must be positive."
    if already_refunded_usd + proposal.amount_usd > order.total_usd:
        return (
            f"Refund of ${proposal.amount_usd:g} would exceed the order total of "
            f"${order.total_usd:g} (${already_refunded_usd:g} already refunded)."
        )
    return None


def redact_card_numbers(text: str) -> str:
    """Replace anything that looks like a card number."""
    return _CARD_NUMBER.sub("[REDACTED CARD]", text)


def contains_card_number(text: str) -> bool:
    return _CARD_NUMBER.search(text) is not None
