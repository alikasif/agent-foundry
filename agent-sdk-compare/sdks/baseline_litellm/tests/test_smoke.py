from pathlib import Path

from refund_baseline_litellm.agent import build_agent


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


# end feature
