import pytest
from langchain_core.messages import AIMessage

from mini_harness.terminal.render import Renderer


def finish_turn(*replies: AIMessage) -> None:
    renderer = Renderer()
    for reply in replies:
        renderer.model_done(reply)
    renderer.turn_done()


def test_token_totals_are_shown_when_the_provider_reports_usage(
    capsys: pytest.CaptureFixture[str],
):
    usage = {"input_tokens": 10, "output_tokens": 4, "total_tokens": 14}

    finish_turn(AIMessage("hi", usage_metadata=usage))

    assert "10 in, 4 out" in capsys.readouterr().out


def test_no_token_totals_without_reported_usage(capsys: pytest.CaptureFixture[str]):
    finish_turn(AIMessage("hi"))

    assert "tokens" not in capsys.readouterr().out
