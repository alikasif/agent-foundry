from refund_core.contract import RefundProposal
from refund_core.guardrails import (
    contains_card_number,
    redact_card_numbers,
    refund_error,
)


def _proposal(amount: float, policy_id: str = "POL-DAMAGED", order: str = "A-17"):
    return RefundProposal(
        order_id=order, amount_usd=amount, method="card", policy_id=policy_id
    )


def test_refund_error_allows_a_valid_refund() -> None:
    assert refund_error(_proposal(120), already_refunded_usd=0) is None


def test_refund_error_blocks_bad_refunds() -> None:
    over_total = refund_error(_proposal(500), already_refunded_usd=0)
    assert over_total is not None and "120" in over_total
    assert refund_error(_proposal(0), already_refunded_usd=0) is not None
    assert refund_error(_proposal(10, order="X"), already_refunded_usd=0) is not None
    unknown_policy = refund_error(_proposal(10, "damaged"), already_refunded_usd=0)
    assert unknown_policy is not None and "POL-DAMAGED" in unknown_policy


def test_refund_error_counts_earlier_refunds() -> None:
    error = refund_error(_proposal(120), already_refunded_usd=120)
    assert error is not None and "already" in error


def test_redacts_card_keeps_ids() -> None:
    text = "pay 4111 1111 1111 1111 for A-17 $120"
    assert redact_card_numbers(text) == "pay [REDACTED CARD] for A-17 $120"
    assert contains_card_number(text)
    assert not contains_card_number("A-17 $120 on 2026-01-15")
