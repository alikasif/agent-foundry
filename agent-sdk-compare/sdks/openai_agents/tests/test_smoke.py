# feature: testing
from pathlib import Path

from refund_core.contract import RefundDecision, RefundProposal
from refund_core.orders import Ledger, ledger_path
from refund_openai_agents.agent import RefundResult, build_agent, result_error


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
    # Declining is part of the output type, so there is no decline tool.
    assert agent.tool_names >= {
        "get_order",
        "refund_policy",
        "remember_preference",
        "issue_refund",
    }


def test_result_must_name_a_refund_the_ledger_issued(tmp_path: Path) -> None:
    ledger = Ledger(ledger_path(tmp_path))
    proposal = RefundProposal(
        order_id="A-17", amount_usd=120, method="card", policy_id="POL-DAMAGED"
    )
    real = ledger.refund(proposal)

    def result(refund_id: str) -> RefundResult:
        decision = RefundDecision(
            **proposal.model_dump(), refund_id=refund_id, summary=""
        )
        return RefundResult(decision=decision)

    assert result_error(result(real), ledger) is None
    assert result_error(result("REF-A17-001"), ledger) is not None


# end feature
