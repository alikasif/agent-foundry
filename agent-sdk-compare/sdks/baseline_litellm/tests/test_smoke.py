from pathlib import Path

import pytest

from refund_baseline_litellm.agent import ThreadState, ToolCall, build_agent
from refund_core.contract import Event
from refund_core.orders import Ledger, ledger_path


# feature: testing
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
        "decline_refund",
    }


async def _ignore(event: Event) -> None:
    pass


@pytest.mark.anyio
async def test_retried_approval_writes_one_refund(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    agent = build_agent(
        tmp_path, "deepseek/deepseek-v4.1-flash-1017", tmp_path / "t.jsonl", "test"
    )
    args = {
        "order_id": "A-17",
        "amount_usd": 120.0,
        "method": "card",
        "policy_id": "POL-DAMAGED",
    }
    pending = ToolCall(id="c1", name="issue_refund", args=args)
    agent._save("t1", ThreadState(customer_id="C2", messages=[], pending=pending))

    async def crash(*args: object) -> None:
        raise RuntimeError("model call failed after the ledger write")

    monkeypatch.setattr(agent, "_refund", crash)
    with pytest.raises(RuntimeError):
        await agent.resume("t1", True, _ignore)
    with pytest.raises(ValueError):
        await agent.resume("t1", True, _ignore)
    assert len(Ledger(ledger_path(tmp_path)).refunds("A-17")) == 1


# end feature
