from pathlib import Path

from refund_core.contract import RefundProposal
from refund_core.orders import Ledger, get_order, ledger_path


def test_get_order_known_and_unknown() -> None:
    order = get_order("A-17")
    assert order is not None
    assert order.total_usd == 120
    assert get_order("X") is None


def test_ledger_round_trip(tmp_path: Path) -> None:
    proposal = RefundProposal(
        order_id="A-17", amount_usd=120, method="card", policy_id="POL-DAMAGED"
    )
    refund_id = Ledger(ledger_path(tmp_path)).refund(proposal)

    assert refund_id.startswith("RF-")
    assert Ledger(ledger_path(tmp_path)).refunds("A-17") == [proposal]
    assert Ledger(ledger_path(tmp_path)).refunds("A-18") == []


def test_refunded_total(tmp_path: Path) -> None:
    ledger = Ledger(ledger_path(tmp_path))
    proposal = RefundProposal(
        order_id="A-17", amount_usd=50, method="card", policy_id="POL-DAMAGED"
    )
    ledger.refund(proposal)
    ledger.refund(proposal)
    assert ledger.refunded_total("A-17") == 100
    assert ledger.refunded_total("A-18") == 0


def test_ledger_knows_the_refund_ids_it_issued(tmp_path: Path) -> None:
    proposal = RefundProposal(
        order_id="A-17", amount_usd=120, method="card", policy_id="POL-DAMAGED"
    )
    refund_id = Ledger(ledger_path(tmp_path)).refund(proposal)

    assert Ledger(ledger_path(tmp_path)).issued(refund_id)
    assert not Ledger(ledger_path(tmp_path)).issued("RF-made-up")
