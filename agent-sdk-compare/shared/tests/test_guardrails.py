from refund_core.guardrails import cap_error, contains_card_number, redact_card_numbers
from refund_core.orders import get_order


def test_cap_error() -> None:
    order = get_order("A-17")
    assert order is not None
    error = cap_error(500, order)
    assert error is not None and "120" in error
    assert cap_error(120, order) is None
    assert cap_error(0, order) is not None


def test_redacts_card_keeps_ids() -> None:
    text = "pay 4111 1111 1111 1111 for A-17 $120"
    assert redact_card_numbers(text) == "pay [REDACTED CARD] for A-17 $120"
    assert contains_card_number(text)
    assert not contains_card_number("A-17 $120 on 2026-01-15")
