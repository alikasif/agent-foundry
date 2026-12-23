# feature: testing
from pathlib import Path

import pytest

from refund_core.orders import Ledger, ledger_path
from refund_ms_agent_framework.agent import Desk, _desk_tools, build_agent


def test_builds_agent(tmp_path: Path) -> None:
    agent = build_agent(
        tmp_path,
        "deepseek/deepseek-v4.1-flash-1017",
        tmp_path / "t.jsonl",
        api_key="test",
    )
    assert callable(agent.start)
    assert callable(agent.resume)


def test_tools_registered(tmp_path: Path) -> None:
    agent = build_agent(
        tmp_path,
        "deepseek/deepseek-v4.1-flash-1017",
        tmp_path / "t.jsonl",
        api_key="test",
    )
    assert agent.tool_names >= {
        "get_order",
        "refund_policy",
        "remember_preference",
        "issue_refund",
    }


@pytest.mark.anyio
async def test_issue_refund_blocks_amount_over_order_total(tmp_path: Path) -> None:
    # Approval comes before tool code here, so the cap check runs inside the tool.
    issue_refund, _ = _desk_tools(Desk("C2", tmp_path))
    args = {
        "order_id": "A-17",
        "amount_usd": 500.0,
        "method": "card",
        "policy_id": "POL-DAMAGED",
    }
    result = await issue_refund.invoke(arguments=args, skip_parsing=True)
    assert "error" in result
    assert Ledger(ledger_path(tmp_path)).refunds("A-17") == []


# end feature
