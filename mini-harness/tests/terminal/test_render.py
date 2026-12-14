import pytest
from langchain_core.messages import AIMessage, ToolMessage

from mini_harness.terminal.render import Renderer, one_line
from tests.fakes import call_tools


def finish_turn(*replies: AIMessage) -> None:
    renderer = Renderer()
    for reply in replies:
        renderer.model_done(reply)
    renderer.turn_done(stopped_at_limit=False)


def test_token_totals_are_shown_when_the_provider_reports_usage(
    capsys: pytest.CaptureFixture[str],
):
    usage = {"input_tokens": 10, "output_tokens": 4, "total_tokens": 14}

    finish_turn(AIMessage("hi", usage_metadata=usage))

    assert "tokens: 10 in / 4 out" in capsys.readouterr().out


def test_no_token_totals_without_reported_usage(capsys: pytest.CaptureFixture[str]):
    finish_turn(AIMessage("hi"))

    assert "tokens" not in capsys.readouterr().out


def test_token_totals_use_thousands_separators(capsys: pytest.CaptureFixture[str]):
    usage = {"input_tokens": 2310, "output_tokens": 184, "total_tokens": 2494}

    finish_turn(AIMessage("hi", usage_metadata=usage))

    assert "tokens: 2,310 in / 184 out" in capsys.readouterr().out


def test_empty_token_does_not_hide_the_reply_text(capsys: pytest.CaptureFixture[str]):
    renderer = Renderer()

    renderer.token("")
    renderer.model_done(AIMessage("the answer"))

    assert capsys.readouterr().out == "the answer\n"


def test_tool_calls_and_results_are_shown_one_line_each(
    capsys: pytest.CaptureFixture[str],
):
    renderer = Renderer()

    renderer.model_done(call_tools(("read_file", {"path": "notes.txt"})))
    renderer.tool_result(ToolMessage("hello\nworld\n!", tool_call_id="call-1"))

    assert capsys.readouterr().out == (
        "[step 1] read_file  path=notes.txt\n         hello | world | !\n"
    )


def test_steps_are_numbered_per_model_reply(capsys: pytest.CaptureFixture[str]):
    renderer = Renderer()

    renderer.model_done(call_tools(("a", {}), ("b", {})))
    renderer.model_done(call_tools(("c", {})))

    assert capsys.readouterr().out.splitlines() == [
        "[step 1] a",
        "[step 1] b",
        "[step 2] c",
    ]


def test_error_results_are_marked(capsys: pytest.CaptureFixture[str]):
    renderer = Renderer()

    renderer.tool_result(ToolMessage("no such file", tool_call_id="1", status="error"))

    assert capsys.readouterr().out == "         error: no such file\n"


def test_text_before_tool_calls_is_kept(capsys: pytest.CaptureFixture[str]):
    renderer = Renderer()
    reply = AIMessage(
        "Looking.",
        tool_calls=[{"type": "tool_call", "name": "a", "args": {}, "id": "1"}],
    )

    renderer.model_done(reply)

    assert capsys.readouterr().out == "Looking.\n[step 1] a\n"


def test_malformed_call_is_shown_not_reported_as_empty(
    capsys: pytest.CaptureFixture[str],
):
    renderer = Renderer()
    reply = AIMessage(
        "",
        invalid_tool_calls=[
            {
                "type": "invalid_tool_call",
                "name": "echo",
                "args": None,
                "id": "bad-1",
                "error": "bad",
            }
        ],
    )

    renderer.model_done(reply)

    assert capsys.readouterr().out == (
        "[step 1] echo  (arguments were not valid JSON)\n"
    )


def test_limit_notice_is_shown(capsys: pytest.CaptureFixture[str]):
    Renderer().turn_done(stopped_at_limit=True)

    assert "step limit reached" in capsys.readouterr().out


def test_one_line_keeps_short_text():
    assert one_line("hello") == "hello"


def test_one_line_cuts_long_lines():
    assert one_line("x" * 100, width=10) == "xxxxxxxxxx..."


def test_one_line_joins_the_non_empty_lines():
    assert one_line("exit code: 0\n1\n\n  2  \nFizz\n") == "exit code: 0 | 1 | 2 | Fizz"


def test_one_line_cuts_the_joined_text():
    assert one_line("abc\ndef", width=5) == "abc |..."


def test_one_line_of_blank_text_is_empty():
    assert one_line(" \n\n") == ""


def test_a_reply_cut_off_by_the_output_limit_is_announced(
    capsys: pytest.CaptureFixture[str],
):
    renderer = Renderer()

    renderer.model_done(
        AIMessage("The answer is", response_metadata={"finish_reason": "length"})
    )

    assert (
        capsys.readouterr().out
        == "The answer is\n(reply cut off by the output limit)\n"
    )


def test_a_reply_that_finished_has_no_cut_off_notice(
    capsys: pytest.CaptureFixture[str],
):
    Renderer().model_done(
        AIMessage("done", response_metadata={"finish_reason": "stop"})
    )

    assert "cut off" not in capsys.readouterr().out
