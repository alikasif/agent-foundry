"""Mock orders and the refund ledger the agents write to."""

import json
from pathlib import Path
from uuid import uuid4

from pydantic import BaseModel

from refund_core.contract import RefundProposal


class Order(BaseModel):
    order_id: str
    item: str
    total_usd: float
    status: str


ORDERS: dict[str, Order] = {
    order.order_id: order
    for order in (
        Order(
            order_id="A-17", item="ceramic mug set", total_usd=120, status="delivered"
        ),
        Order(order_id="A-18", item="phone case", total_usd=40, status="delivered"),
        Order(order_id="A-19", item="laptop", total_usd=900, status="delivered"),
    )
}


def get_order(order_id: str) -> Order | None:
    """Return the order, or None when no such order exists."""
    return ORDERS.get(order_id)


def ledger_path(state_dir: Path) -> Path:
    """Where a run's refunds are recorded."""
    return state_dir / "refunds.jsonl"


class Ledger:
    """Append-only record of issued refunds, one JSON line each."""

    def __init__(self, path: Path) -> None:
        self._path = path

    def refund(self, proposal: RefundProposal) -> str:
        """Record an approved refund and return its id."""
        refund_id = "RF-" + uuid4().hex[:8]
        row = {**proposal.model_dump(), "refund_id": refund_id}
        self._path.parent.mkdir(parents=True, exist_ok=True)
        with self._path.open("a", encoding="utf-8") as file:
            file.write(json.dumps(row) + "\n")
        return refund_id

    def issued(self, refund_id: str) -> bool:
        """Whether this ledger recorded a refund with this id."""
        if not self._path.exists():
            return False
        lines = self._path.read_text(encoding="utf-8").splitlines()
        return any(json.loads(line).get("refund_id") == refund_id for line in lines)

    def refunds(self, order_id: str | None = None) -> list[RefundProposal]:
        """All recorded refunds, optionally for one order."""
        if not self._path.exists():
            return []
        lines = self._path.read_text(encoding="utf-8").splitlines()
        refunds = [RefundProposal.model_validate(json.loads(line)) for line in lines]
        return [r for r in refunds if order_id is None or r.order_id == order_id]

    def refunded_total(self, order_id: str) -> float:
        """Dollars already refunded on this order."""
        return sum(refund.amount_usd for refund in self.refunds(order_id))
