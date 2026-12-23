# feature: testing
from pathlib import Path

from refund_ms_agent_framework.agent import build_agent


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


# end feature
