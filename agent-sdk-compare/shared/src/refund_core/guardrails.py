"""Checks every SDK wires in its own way: the refund cap and card redaction."""

import re

from refund_core.orders import Order

_CARD_NUMBER = re.compile(r"\b\d(?:[ -]?\d){12,18}\b")


def cap_error(amount_usd: float, order: Order) -> str | None:
    """Why this refund amount is not allowed, or None when it is."""
    if amount_usd <= 0:
        return "Refund amount must be positive."
    if amount_usd > order.total_usd:
        return (
            f"Refund of ${amount_usd:g} exceeds the order total of "
            f"${order.total_usd:g}."
        )
    return None


def redact_card_numbers(text: str) -> str:
    """Replace anything that looks like a card number."""
    return _CARD_NUMBER.sub("[REDACTED CARD]", text)


def contains_card_number(text: str) -> bool:
    return _CARD_NUMBER.search(text) is not None
