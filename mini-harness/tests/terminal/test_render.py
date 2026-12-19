import sys

import pytest
from langchain_core.messages import AIMessage, AIMessageChunk, ToolMessage
from langchain_core.outputs import ChatGenerationChunk

from mini_harness.karen.changes import Change, NotCopied
from mini_harness.karen.inspect import Inspection
from mini_harness.karen.report import Item, Report
from mini_harness.sandbox.base import CodeResult
from mini_harness.terminal.render import (
    CodePrinter,
    KarenPrinter,
    Renderer,
    TokenPrinter,
    one_line,
)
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


def test_one_line_keeps_short_text():
    assert one_line("hello") == "hello"


def test_one_line_cuts_long_lines():
    assert one_line("x" * 100, width=10) == "xxxxxxxxxx..."


def test_one_line_joins_the_non_empty_lines():
    assert one_line("exit code: 0\n1\n\n  2  \nFizz\n") == "exit code: 0 | 1 | 2 | Fizz"


def test_one_line_cuts_the_joined_text():
    assert one_line("abc\ndef", width=5) == "abc |..."


def test_one_line_turns_a_tab_into_a_space():
    assert one_line("a\tb") == "a b"


@pytest.mark.parametrize(
    "text",
    [
        "a\x1b[2K\x1b[1Ab",
        "a\x08b",
        "a\x1b]0;title\x07b",
        "a\x7fb",
        "a\x9bb",
        "a\ud800b",
    ],
    ids=["erase line", "backspace", "window title", "delete", "csi", "surrogate"],
)
def test_one_line_replaces_characters_that_are_not_printable(text: str):
    shown = one_line(text)

    assert shown.isprintable()
    assert shown.startswith("a")
    assert "\ufffd" in shown


def test_one_line_keeps_accents_and_emoji():
    assert one_line("caf\u00e9 \U0001f600") == "caf\u00e9 \U0001f600"


@pytest.mark.parametrize(
    "text",
    [
        "10\u00a0000",
        "10\u202f000",
        "a\u200bb",
        "\U0001f469\u200d\U0001f4bb",
        "\u0645\u06cc\u200c\u062e\u0648\u0627\u0647\u0645",
    ],
    ids=["no-break space", "narrow no-break", "zero-width space", "emoji", "persian"],
)
def test_one_line_keeps_invisible_characters_that_are_part_of_the_text(text: str):
    assert one_line(text) == text


@pytest.mark.parametrize("code", ["\u202e", "\u2066", "\u200f", "\u061c"])
def test_one_line_replaces_text_direction_codes(code: str):
    assert one_line(f"a{code}b") == "a\ufffdb"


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


# --- CodePrinter ---


def test_a_started_block_says_its_language_and_its_size(
    capsys: pytest.CaptureFixture[str],
):
    CodePrinter().started("python", "a = 1\nb = 2\nprint(a + b)\n")

    assert capsys.readouterr().out == "[run] python, 3 lines\n"


def test_a_block_of_one_line_is_not_plural(capsys: pytest.CaptureFixture[str]):
    CodePrinter().started("python", "print(1)")

    assert capsys.readouterr().out == "[run] python, 1 line\n"


def test_a_finished_block_shows_each_part_that_has_text_on_its_own_line(
    capsys: pytest.CaptureFixture[str],
):
    result = CodeResult("a\nb\n", "warn\n", None, None)

    CodePrinter().finished(result)

    assert capsys.readouterr().out == "      stdout: a | b\n      stderr: warn\n"


def test_an_exception_shows_the_last_line_of_the_traceback(
    capsys: pytest.CaptureFixture[str],
):
    traceback = (
        "Traceback (most recent call last):\n"
        '  File "<code>", line 1, in <module>\n'
        "ZeroDivisionError: division by zero\n\n"
    )

    CodePrinter().finished(CodeResult("", "", traceback, None))

    assert capsys.readouterr().out == (
        "      exception: ZeroDivisionError: division by zero\n"
    )


def test_an_exception_group_shows_a_line_with_text_not_its_border(
    capsys: pytest.CaptureFixture[str],
):
    traceback = (
        "  | ExceptionGroup: errors (1 sub-exception)\n"
        "  +-+---------------- 1 ----------------\n"
        "    | ValueError: boom\n"
        "    +------------------------------------\n"
    )

    CodePrinter().finished(CodeResult("", "", traceback, None))

    assert capsys.readouterr().out == "      exception: | ValueError: boom\n"


def test_a_finished_block_with_no_text_says_so(capsys: pytest.CaptureFixture[str]):
    CodePrinter().finished(CodeResult(" \n", "", None, None))

    assert capsys.readouterr().out == "      (no output)\n"


def test_long_output_is_cut_to_one_line(capsys: pytest.CaptureFixture[str]):
    CodePrinter().finished(CodeResult("x" * 500, "", None, None))

    [line] = capsys.readouterr().out.splitlines()
    assert len(line) < 100


def test_a_block_that_was_not_run_has_its_own_heading(
    capsys: pytest.CaptureFixture[str],
):
    CodePrinter().refused("unknown option 'timeout=5', so the block was not run")

    assert capsys.readouterr().out == (
        "[not run] unknown option 'timeout=5', so the block was not run\n"
    )


def test_a_search_shows_its_query_indented_like_the_results(
    capsys: pytest.CaptureFixture[str],
):
    CodePrinter().searched("python release date")

    assert capsys.readouterr().out == "      search: python release date\n"


def test_a_query_cannot_erase_its_own_line(capsys: pytest.CaptureFixture[str]):
    CodePrinter().searched("a\x1b[2K\x1b[1Ab")

    assert "\x1b" not in capsys.readouterr().out


def test_output_cannot_erase_its_own_line(capsys: pytest.CaptureFixture[str]):
    CodePrinter().finished(CodeResult("a\x1b[2Kb", "", None, None))

    assert "\x1b" not in capsys.readouterr().out


def test_a_long_query_is_cut_to_one_line(capsys: pytest.CaptureFixture[str]):
    CodePrinter().searched("first\nsecond " + "x" * 500)

    [line] = capsys.readouterr().out.splitlines()
    assert line.startswith("      search: first | second ")
    assert len(line) < 120


def test_the_answer_is_printed_in_full(capsys: pytest.CaptureFixture[str]):
    answer = "first\n" + "x" * 30_000 + "\nlast"

    CodePrinter().answered(answer)

    assert capsys.readouterr().out == answer + "\n"


@pytest.mark.parametrize(
    ("text", "shown"),
    [
        ("a\x1b]52;c;Zm9v\x07b", "a\ufffd]52;c;Zm9v\ufffdb"),
        ("a\x1b[1A\x1b[2Kb", "a\ufffd[1A\ufffd[2Kb"),
        ("a\rb", "a\ufffdb"),
        ("a\x08b", "a\ufffdb"),
        ("a\u202eb", "a\ufffdb"),
    ],
    ids=["clipboard", "erase line", "carriage return", "backspace", "direction"],
)
def test_the_answer_cannot_carry_terminal_commands(
    text: str, shown: str, capsys: pytest.CaptureFixture[str]
):
    CodePrinter().answered(text)

    assert capsys.readouterr().out == shown + "\n"


def test_the_answer_keeps_its_line_ends_and_tabs(capsys: pytest.CaptureFixture[str]):
    CodePrinter().answered("a\tb\r\nc\nd")

    assert capsys.readouterr().out == "a\tb\nc\nd\n"


# --- reasoning ---

DIM = "\x1b[2m"
RESET = "\x1b[0m"


def stream_chunk(text: str = "", reasoning: str = "") -> ChatGenerationChunk:
    kwargs = {"reasoning_content": reasoning} if reasoning else {}
    return ChatGenerationChunk(
        message=AIMessageChunk(content=text, additional_kwargs=kwargs)
    )


def on_token(printer: TokenPrinter, chunk: ChatGenerationChunk) -> None:
    printer.on_llm_new_token(chunk.text, chunk=chunk)


def test_reasoning_is_shown_as_one_thinking_line_and_a_new_line_starts_the_reply(
    capsys: pytest.CaptureFixture[str],
):
    renderer = Renderer()
    printer = TokenPrinter(renderer, show_reasoning=True)

    on_token(printer, stream_chunk(reasoning="Let me "))
    on_token(printer, stream_chunk(reasoning="think."))
    on_token(printer, stream_chunk(text="The answer"))
    renderer.model_done(AIMessage("The answer"))

    assert capsys.readouterr().out == "thinking...\nThe answer\n"


def test_the_reasoning_text_is_never_printed(capsys: pytest.CaptureFixture[str]):
    printer = TokenPrinter(Renderer(), show_reasoning=True)

    on_token(printer, stream_chunk(reasoning="secret plans"))

    assert "secret" not in capsys.readouterr().out


def test_thinking_is_dim_in_a_terminal(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setattr(sys.stdout, "isatty", lambda: True)
    printer = TokenPrinter(Renderer(), show_reasoning=True)

    on_token(printer, stream_chunk(reasoning="hmm"))

    assert capsys.readouterr().out == f"{DIM}thinking...{RESET}"


def test_thinking_is_plain_when_output_is_piped(capsys: pytest.CaptureFixture[str]):
    printer = TokenPrinter(Renderer(), show_reasoning=True)

    on_token(printer, stream_chunk(reasoning="hmm"))

    assert capsys.readouterr().out == "thinking..."


def test_reasoning_is_not_shown_unless_asked_for(capsys: pytest.CaptureFixture[str]):
    renderer = Renderer()
    printer = TokenPrinter(renderer)

    on_token(printer, stream_chunk(reasoning="hmm"))
    on_token(printer, stream_chunk(text="answer"))
    renderer.model_done(AIMessage("answer"))

    assert capsys.readouterr().out == "answer\n"


def test_a_reply_that_streamed_only_reasoning_still_says_it_had_no_text(
    capsys: pytest.CaptureFixture[str],
):
    renderer = Renderer()
    printer = TokenPrinter(renderer, show_reasoning=True)

    on_token(printer, stream_chunk(reasoning="hmm"))
    renderer.model_done(AIMessage(""))

    assert capsys.readouterr().out == "thinking...\n(no reply)\n"


def test_text_that_was_not_streamed_is_printed_after_the_thinking_line(
    capsys: pytest.CaptureFixture[str],
):
    renderer = Renderer()
    printer = TokenPrinter(renderer, show_reasoning=True)

    on_token(printer, stream_chunk(reasoning="hmm"))
    renderer.model_done(AIMessage("the answer"))

    assert capsys.readouterr().out == "thinking...\nthe answer\n"


def test_each_reply_has_its_own_thinking_line(capsys: pytest.CaptureFixture[str]):
    renderer = Renderer()
    printer = TokenPrinter(renderer, show_reasoning=True)

    on_token(printer, stream_chunk(reasoning="one"))
    on_token(printer, stream_chunk(text="A"))
    renderer.model_done(AIMessage("A"))
    on_token(printer, stream_chunk(reasoning="two"))
    on_token(printer, stream_chunk(text="B"))
    renderer.model_done(AIMessage("B"))

    assert capsys.readouterr().out == "thinking...\nA\nthinking...\nB\n"


def test_reasoning_that_arrives_after_text_does_not_print_thinking_again(
    capsys: pytest.CaptureFixture[str],
):
    renderer = Renderer()
    printer = TokenPrinter(renderer, show_reasoning=True)

    on_token(printer, stream_chunk(reasoning="one"))
    on_token(printer, stream_chunk(text="Hello"))
    on_token(printer, stream_chunk(reasoning="two"))
    on_token(printer, stream_chunk(text=" world"))
    on_token(printer, stream_chunk(reasoning="three"))
    renderer.model_done(AIMessage("Hello world"))

    assert capsys.readouterr().out == "thinking...\nHello world\n"


# --- Karen ---


def item(status: str, requirement: str = "does it", evidence: str = "saw it") -> Item:
    return Item.model_validate(
        {"requirement": requirement, "status": status, "evidence": evidence}
    )


def changes(count: int) -> list[Change]:
    return [Change(f"f{number}.txt", "added", None) for number in range(count)]


def test_it_says_how_many_files_she_is_checking(capsys: pytest.CaptureFixture[str]):
    KarenPrinter().checking(changes(2))

    assert capsys.readouterr().out == "[karen] checking 2 changed files\n"


def test_one_file_is_not_plural(capsys: pytest.CaptureFixture[str]):
    KarenPrinter().checking(changes(1))

    assert capsys.readouterr().out == "[karen] checking 1 changed file\n"


def test_a_go_says_how_many_points_were_proven_and_her_tokens(
    capsys: pytest.CaptureFixture[str],
):
    report = Report(items=[item("proven"), item("proven")])

    KarenPrinter().judged(Inspection(report, 12_614, 2_735))

    assert capsys.readouterr().out == (
        "[karen] go: 2 of 2 points proven\nkaren tokens: 12,614 in / 2,735 out\n"
    )


def test_one_point_is_not_plural(capsys: pytest.CaptureFixture[str]):
    KarenPrinter().judged(Inspection(Report(items=[item("proven")]), 1, 1))

    assert "[karen] go: 1 of 1 point proven\n" in capsys.readouterr().out


def test_a_no_lists_each_point_that_failed_with_its_evidence(
    capsys: pytest.CaptureFixture[str],
):
    report = Report(
        items=[
            item("proven"),
            item("contradicted", "punctuation removed", "slugify('A, b!') -> 'a,-b!'"),
            item("not_proven", "tests would catch it", "could not run them"),
        ]
    )

    KarenPrinter().judged(Inspection(report, 10, 5))

    assert capsys.readouterr().out == (
        "[karen] no: 2 of 3 points failed\n"
        "        contradicted: punctuation removed | slugify('A, b!') -> 'a,-b!'\n"
        "        not proven: tests would catch it | could not run them\n"
        "karen tokens: 10 in / 5 out\n"
    )


def test_a_proven_point_with_no_evidence_is_shown_as_failed(
    capsys: pytest.CaptureFixture[str],
):
    report = Report(items=[item("proven", "it works", "  ")])

    KarenPrinter().judged(Inspection(report, 1, 1))

    out = capsys.readouterr().out
    assert "[karen] no: 1 of 1 point failed\n" in out
    assert "        no evidence: it works\n" in out


def test_a_report_with_no_points_is_a_no(capsys: pytest.CaptureFixture[str]):
    KarenPrinter().judged(Inspection(Report(items=[]), 1, 1))

    assert capsys.readouterr().out.startswith("[karen] no: she listed no points\n")


def test_unrequested_changes_are_shown_under_a_go_and_do_not_change_it(
    capsys: pytest.CaptureFixture[str],
):
    report = Report(items=[item("proven")], unrequested=["also made notes.txt"])

    KarenPrinter().judged(Inspection(report, 1, 1))

    assert capsys.readouterr().out.startswith(
        "[karen] go: 1 of 1 point proven\n        unrequested: also made notes.txt\n"
    )


def test_no_usable_report_says_the_work_was_not_checked(
    capsys: pytest.CaptureFixture[str],
):
    KarenPrinter().judged(Inspection(None, 40, 8))

    assert capsys.readouterr().out == (
        "[karen] not checked: she gave no usable report\nkaren tokens: 40 in / 8 out\n"
    )


def test_no_tokens_line_when_her_model_reported_none(
    capsys: pytest.CaptureFixture[str],
):
    KarenPrinter().judged(Inspection(Report(items=[item("proven")]), 0, 0))

    assert "tokens" not in capsys.readouterr().out


def test_a_turn_that_ended_without_an_answer_is_not_checked(
    capsys: pytest.CaptureFixture[str],
):
    KarenPrinter().not_checked("the turn ended without an answer")

    assert capsys.readouterr().out == (
        "[karen] not checked: the turn ended without an answer\n"
    )


def test_every_search_she_makes_is_shown(capsys: pytest.CaptureFixture[str]):
    KarenPrinter().searched("slugify rules")

    assert capsys.readouterr().out == "[karen] search: slugify rules\n"


def test_what_she_runs_is_not_shown(capsys: pytest.CaptureFixture[str]):
    printer = KarenPrinter()

    printer.started("python", "print(1)")
    printer.refused("a reason")
    printer.answered("an answer")

    assert capsys.readouterr().out == ""


def test_her_words_and_queries_cannot_carry_terminal_commands_or_extra_lines(
    capsys: pytest.CaptureFixture[str],
):
    nasty = "\x1b[2K\rsaid\nmore \u202etext"
    report = Report(items=[item("contradicted", nasty, nasty)], unrequested=[nasty])
    printer = KarenPrinter()

    printer.judged(Inspection(report, 1, 1))
    printer.searched(nasty)

    out = capsys.readouterr().out
    assert "\x1b" not in out
    assert "\r" not in out
    assert "\u202e" not in out
    assert all(
        line.startswith(("[karen]", "        ", "karen tokens"))
        for line in out.splitlines()
    )


def test_a_long_finding_is_cut_to_one_line(capsys: pytest.CaptureFixture[str]):
    report = Report(items=[item("contradicted", "x" * 1_000, "y" * 1_000)])

    KarenPrinter().judged(Inspection(report, 1, 1))

    lines = capsys.readouterr().out.splitlines()
    assert len(lines) == 3
    assert len(lines[1]) < 250


def test_files_that_could_not_be_copied_are_named_on_one_line(
    capsys: pytest.CaptureFixture[str],
):
    inspection = Inspection(
        Report(items=[item("proven")]), 1, 1, NotCopied(("a.bin", "sub"))
    )

    KarenPrinter().judged(inspection)

    assert capsys.readouterr().out.startswith(
        "[karen] could not copy: a.bin, sub\n[karen] go:"
    )


def test_names_of_files_that_could_not_be_copied_cannot_carry_terminal_commands(
    capsys: pytest.CaptureFixture[str],
):
    nasty = "\x1b[2Kevil\nname"

    KarenPrinter().judged(Inspection(None, 1, 1, NotCopied((nasty,))))

    out = capsys.readouterr().out
    assert "\x1b" not in out
    assert out.splitlines()[0].startswith("[karen] could not copy: ")
    assert out.splitlines()[1].startswith("[karen] not checked")


def test_the_files_beyond_the_named_ones_are_counted_on_the_same_line(
    capsys: pytest.CaptureFixture[str],
):
    inspection = Inspection(
        Report(items=[item("proven")]), 1, 1, NotCopied(("a.bin",), 7)
    )

    KarenPrinter().judged(inspection)

    assert capsys.readouterr().out.startswith(
        "[karen] could not copy: a.bin and 7 more\n"
    )


def test_it_says_when_the_work_is_sent_back(capsys: pytest.CaptureFixture[str]):
    KarenPrinter().sent_back()

    assert capsys.readouterr().out == "[karen] sent back for one more attempt\n"
