from pathlib import Path

import pytest
from langchain_core.messages import AIMessage
from langchain_core.tools import tool
from langgraph.graph.state import CompiledStateGraph

from mini_harness.agent.graph import build_agent
from mini_harness.codeact.graph import build_code_agent
from mini_harness.karen.inspect import Inspection, Job
from mini_harness.karen.report import Item, Report
from mini_harness.router.choose import Exchange, Mode
from mini_harness.router.conversation import Conversation
from mini_harness.sandbox.base import CodeResult
from mini_harness.terminal.chat import Workbench, chat, run_turn
from mini_harness.terminal.render import CodePrinter, KarenPrinter
from tests.fakes import (
    FakeCodeSession,
    FakeProgress,
    FakeSave,
    FakeSearch,
    FakeVerdicts,
    ReasoningModel,
    ScriptedInspector,
    ScriptedModel,
    StreamingModel,
    call_tools,
    ends_normally,
    unchecked,
)


@pytest.fixture
def work(tmp_path: Path) -> Workbench:
    """A workbench on an empty folder for a turn that changes no file."""
    return unchecked(tmp_path)


def alone(agent: CompiledStateGraph, mode: Mode = "react") -> Conversation:
    """A conversation with one loop, so no model chooses and nothing is copied."""
    return Conversation({mode: agent})


def type_lines(monkeypatch: pytest.MonkeyPatch, lines: list[str]) -> None:
    """Make input() return the given lines, then raise EOFError like a closed pipe."""
    remaining = iter(lines)

    def fake_input(prompt: str = "") -> str:
        try:
            return next(remaining)
        except StopIteration:
            raise EOFError from None

    monkeypatch.setattr("builtins.input", fake_input)


def test_turn_prints_the_reply(capsys: pytest.CaptureFixture[str], work: Workbench):
    agent = build_agent(ScriptedModel(["hi there"]), [], "be brief", FakeSave())

    run_turn(alone(agent), "hello", work)

    assert capsys.readouterr().out == "hi there\n"


def test_whitespace_reply_is_reported(
    capsys: pytest.CaptureFixture[str], work: Workbench
):
    agent = build_agent(ScriptedModel(["  \n"]), [], "be brief", FakeSave())

    run_turn(alone(agent), "hello", work)

    assert "(no reply)" in capsys.readouterr().out


def test_empty_reply_is_reported(capsys: pytest.CaptureFixture[str], work: Workbench):
    agent = build_agent(ScriptedModel([""]), [], "be brief", FakeSave())

    run_turn(alone(agent), "hello", work)

    assert "(no reply)" in capsys.readouterr().out


def test_chat_stops_on_exit(monkeypatch: pytest.MonkeyPatch, work: Workbench):
    model = ScriptedModel(["hi"])
    type_lines(monkeypatch, ["hello", "exit", "never asked"])

    chat(alone(build_agent(model, [], "be brief", FakeSave())), work)

    assert len(model.received) == 1


def test_chat_stops_at_end_of_input(monkeypatch: pytest.MonkeyPatch, work: Workbench):
    model = ScriptedModel(["hi"])
    type_lines(monkeypatch, ["hello"])

    chat(alone(build_agent(model, [], "be brief", FakeSave())), work)

    assert len(model.received) == 1


def test_streamed_reply_is_printed_once(
    capsys: pytest.CaptureFixture[str], work: Workbench
):
    model = StreamingModel(
        messages=iter([AIMessage("hello streaming world")]), streaming=True
    )

    run_turn(alone(build_agent(model, [], "be brief", FakeSave())), "hi", work)

    assert capsys.readouterr().out == "hello streaming world\n"


def test_each_streamed_reply_is_printed_once(
    capsys: pytest.CaptureFixture[str], work: Workbench
):
    model = StreamingModel(
        messages=iter([AIMessage("first answer"), AIMessage("second answer")]),
        streaming=True,
    )
    conversation = alone(build_agent(model, [], "be brief", FakeSave()))

    run_turn(conversation, "one", work)
    run_turn(conversation, "two", work)

    assert capsys.readouterr().out == "first answer\nsecond answer\n"


@tool
def echo(text: str) -> str:
    """Return the text."""
    return text


def test_tool_steps_and_the_answer_are_printed(
    capsys: pytest.CaptureFixture[str], work: Workbench
):
    model = ScriptedModel([call_tools(("echo", {"text": "hi"})), "all done"])

    run_turn(alone(build_agent(model, [echo], "be brief", FakeSave())), "go", work)

    assert capsys.readouterr().out == (
        "[step 1] echo  text=hi\n         hi\nall done\n"
    )


def test_failed_tool_calls_are_shown_as_errors(
    capsys: pytest.CaptureFixture[str], work: Workbench
):
    model = ScriptedModel([call_tools(("nope", {})), "ok"])

    run_turn(alone(build_agent(model, [echo], "be brief", FakeSave())), "go", work)

    assert "error: " in capsys.readouterr().out


def test_hitting_the_step_limit_is_announced(
    capsys: pytest.CaptureFixture[str], work: Workbench
):
    model = ScriptedModel([call_tools(("echo", {"text": "again"})) for _ in range(5)])
    agent = build_agent(model, [echo], "be brief", FakeSave(), max_steps=2)

    run_turn(alone(agent), "go", work)

    assert "step limit reached" in capsys.readouterr().out


def test_no_limit_notice_when_the_agent_answers(
    capsys: pytest.CaptureFixture[str], work: Workbench
):
    model = ScriptedModel([call_tools(("echo", {"text": "hi"})), "all done"])

    run_turn(
        alone(build_agent(model, [echo], "be brief", FakeSave(), max_steps=2)),
        "go",
        work,
    )

    assert "step limit" not in capsys.readouterr().out


def test_a_code_loop_cut_short_by_the_step_limit_is_announced(
    capsys: pytest.CaptureFixture[str],
    work: Workbench,
):
    blocks = [ends_normally("Again.\n```python run\npass\n```") for _ in range(5)]
    model = ScriptedModel([*blocks])
    session = FakeCodeSession([CodeResult("", "", None, None) for _ in range(5)])
    agent = build_code_agent(
        model,
        session,
        FakeSearch(),
        FakeProgress(),
        "be brief",
        FakeSave(),
        max_steps=2,
    )

    run_turn(alone(agent, "codeact"), "go", work)

    assert "step limit reached" in capsys.readouterr().out


def test_no_limit_notice_when_the_code_loop_answers(
    capsys: pytest.CaptureFixture[str],
    work: Workbench,
):
    block = ends_normally("Now.\n```python run\npass\n```")
    model = ScriptedModel([block, ends_normally("all done")])
    session = FakeCodeSession([CodeResult("", "", None, None)])
    agent = build_code_agent(
        model,
        session,
        FakeSearch(),
        FakeProgress(),
        "be brief",
        FakeSave(),
        max_steps=2,
    )

    run_turn(alone(agent, "codeact"), "go", work)

    assert "step limit" not in capsys.readouterr().out


def code_block(code: str):
    return ends_normally(f"Now.\n```python run\n{code}\n```")


def test_a_final_answer_is_printed_once_after_what_the_block_printed(
    capsys: pytest.CaptureFixture[str],
    work: Workbench,
):
    model = ScriptedModel([code_block("print('table')\nFINAL('answer')")])
    session = FakeCodeSession([CodeResult("table\n", "", None, "answer")])
    agent = build_code_agent(
        model, session, FakeSearch(), CodePrinter(), "be brief", FakeSave()
    )

    run_turn(alone(agent, "codeact"), "go", work)

    out = capsys.readouterr().out
    assert out.endswith("[run] python, 2 lines\ntable\nanswer\n")
    assert out.count("table\nanswer") == 1


def test_a_final_answer_at_the_step_limit_is_not_reported_as_cut_short(
    capsys: pytest.CaptureFixture[str],
    work: Workbench,
):
    model = ScriptedModel([code_block("FINAL(1)")])
    session = FakeCodeSession([CodeResult("", "", None, "1")])
    agent = build_code_agent(
        model,
        session,
        FakeSearch(),
        FakeProgress(),
        "be brief",
        FakeSave(),
        max_steps=1,
    )

    run_turn(alone(agent, "codeact"), "go", work)

    assert "step limit" not in capsys.readouterr().out


def test_a_code_turn_prints_each_block_its_result_and_the_reply(
    capsys: pytest.CaptureFixture[str],
    work: Workbench,
):
    model = ScriptedModel([code_block("print(2**10)"), ends_normally("It is 1024.")])
    session = FakeCodeSession([CodeResult("1024\n", "", None, None)])
    agent = build_code_agent(
        model, session, FakeSearch(), CodePrinter(), "be brief", FakeSave()
    )

    run_turn(alone(agent, "codeact"), "go", work)

    assert capsys.readouterr().out == (
        "Now.\n```python run\nprint(2**10)\n```\n"
        "[run] python, 1 line\n"
        "      stdout: 1024\n"
        "It is 1024.\n"
    )


def streams_reasoning() -> ReasoningModel:
    return ReasoningModel(
        messages=iter([]),
        streaming=True,
        reasoning="Let me think.",
        answer="Done.",
    )


def test_reasoning_is_shown_as_a_thinking_line_in_codeact_mode(
    capsys: pytest.CaptureFixture[str],
    work: Workbench,
):
    agent = build_code_agent(
        streams_reasoning(),
        FakeCodeSession([]),
        FakeSearch(),
        CodePrinter(),
        "x",
        FakeSave(),
    )

    run_turn(alone(agent, "codeact"), "go", work)

    assert capsys.readouterr().out == "thinking...\nDone.\n"


def test_reasoning_is_not_shown_in_react_mode(
    capsys: pytest.CaptureFixture[str], work: Workbench
):
    run_turn(
        alone(build_agent(streams_reasoning(), [], "be brief", FakeSave())), "go", work
    )

    assert capsys.readouterr().out == "Done.\n"


def test_chat_shows_the_reasoning_of_a_codeact_turn(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], work: Workbench
):
    type_lines(monkeypatch, ["hello"])
    agent = build_code_agent(
        streams_reasoning(),
        FakeCodeSession([]),
        FakeSearch(),
        CodePrinter(),
        "x",
        FakeSave(),
    )

    chat(alone(agent, "codeact"), work)

    assert capsys.readouterr().out == "thinking...\nDone.\n"


# --- the harness picks the mode ---


def routed(
    router_replies: list[str | AIMessage],
    react: list[str | AIMessage],
    code: list[str | AIMessage],
    results: list[CodeResult] | None = None,
) -> Conversation:
    """Both loops, scripted, and a router that gives the given replies."""
    loops: dict[Mode, CompiledStateGraph] = {
        "react": build_agent(ScriptedModel(react), [echo], "react prompt", FakeSave()),
        "codeact": build_code_agent(
            ScriptedModel(code),
            FakeCodeSession(results or []),
            FakeSearch(),
            CodePrinter(),
            "code prompt",
            FakeSave(),
        ),
    }
    return Conversation(loops, ScriptedModel(router_replies))


def test_the_mode_the_router_chose_is_printed_first_for_react(
    capsys: pytest.CaptureFixture[str],
    work: Workbench,
):
    conversation = routed(["tools"], ["hi there"], [])

    run_turn(conversation, "hello", work)

    assert capsys.readouterr().out == "[mode] react\nhi there\n"


def test_the_mode_the_router_chose_is_printed_first_for_codeact(
    capsys: pytest.CaptureFixture[str],
    work: Workbench,
):
    conversation = routed(
        ["code"],
        [],
        [code_block("print(2**10)"), ends_normally("ok")],
        [CodeResult("1024\n", "", None, None)],
    )

    run_turn(conversation, "compute", work)

    assert capsys.readouterr().out.startswith(
        "[mode] codeact\nNow.\n```python run\nprint(2**10)\n```\n[run] python"
    )


def test_a_streaming_routing_reply_is_not_printed(
    capsys: pytest.CaptureFixture[str],
    work: Workbench,
):
    router = StreamingModel(messages=iter([AIMessage("tools")]), streaming=True)
    loops: dict[Mode, CompiledStateGraph] = {
        "react": build_agent(ScriptedModel(["hi"]), [echo], "p", FakeSave()),
        "codeact": build_code_agent(
            ScriptedModel([]),
            FakeCodeSession([]),
            FakeSearch(),
            CodePrinter(),
            "p",
            FakeSave(),
        ),
    }

    run_turn(Conversation(loops, router), "hello", work)

    assert capsys.readouterr().out == "[mode] react\nhi\n"


def test_a_conversation_with_one_loop_prints_no_mode_line(
    capsys: pytest.CaptureFixture[str],
    work: Workbench,
):
    run_turn(
        alone(build_agent(ScriptedModel(["hi"]), [], "p", FakeSave()), "codeact"),
        "hello",
        work,
    )

    assert "[mode]" not in capsys.readouterr().out


def test_the_routing_tokens_count_in_the_turns_total(
    capsys: pytest.CaptureFixture[str],
    work: Workbench,
):
    routing = AIMessage(
        "tools",
        usage_metadata={"input_tokens": 10, "output_tokens": 1, "total_tokens": 11},
    )
    reply = AIMessage(
        "hi", usage_metadata={"input_tokens": 5, "output_tokens": 2, "total_tokens": 7}
    )

    run_turn(routed([routing], [reply], []), "hello", work)

    assert capsys.readouterr().out.endswith("tokens: 15 in / 3 out\n")


def test_the_routing_tokens_show_even_when_the_loop_reports_none(
    capsys: pytest.CaptureFixture[str],
    work: Workbench,
):
    routing = AIMessage(
        "tools",
        usage_metadata={"input_tokens": 10, "output_tokens": 1, "total_tokens": 11},
    )

    run_turn(routed([routing], ["hi"], []), "hello", work)

    assert capsys.readouterr().out.endswith("tokens: 10 in / 1 out\n")


def test_the_next_question_is_routed_with_the_last_exchange(
    capsys: pytest.CaptureFixture[str],
    work: Workbench,
):
    router = ScriptedModel(["tools", "tools"])
    loops: dict[Mode, CompiledStateGraph] = {
        "react": build_agent(ScriptedModel(["one", "two"]), [], "p", FakeSave()),
        "codeact": build_code_agent(
            ScriptedModel([]),
            FakeCodeSession([]),
            FakeSearch(),
            CodePrinter(),
            "p",
            FakeSave(),
        ),
    }
    conversation = Conversation(loops, router)

    run_turn(conversation, "first", work)
    run_turn(conversation, "second", work)

    assert "Last answer: one" in router.received[1][1].text


# --- she inspects the work ---


def writes_notes(root: Path):
    """A tool that writes a file in the workspace, as an agent's work would."""

    @tool
    def write_note(name: str) -> str:
        """Write a note file."""
        (root / name).write_text("hello\n")
        return "written"

    return write_note


GOOD = Inspection(
    Report(items=[Item(requirement="r", status="proven", evidence="e")]), 100, 20
)


def notes_agent(root: Path, *replies: str | AIMessage, max_steps: int = 30):
    tool = writes_notes(root)
    return build_agent(ScriptedModel([*replies]), [tool], "p", FakeSave(), max_steps)


def test_a_turn_that_changed_a_file_is_inspected_after_the_reply_is_printed(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
):
    agent = notes_agent(
        tmp_path, call_tools(("write_note", {"name": "a.txt"})), "Wrote it."
    )
    inspector = ScriptedInspector([GOOD])

    run_turn(
        alone(agent), "write a note", Workbench(tmp_path, inspector, KarenPrinter())
    )

    [job] = inspector.jobs
    assert (job.request, job.earlier, job.answer) == ("write a note", None, "Wrote it.")
    assert [(change.path, change.kind) for change in job.changes] == [
        ("a.txt", "added")
    ]
    assert capsys.readouterr().out.endswith(
        "Wrote it.\n"
        "[karen] checking 1 changed file\n"
        "[karen] go: 1 of 1 point proven\n"
        "karen tokens: 100 in / 20 out\n"
    )


def test_her_no_is_shown_with_the_reason(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
):
    agent = notes_agent(
        tmp_path, call_tools(("write_note", {"name": "a.txt"})), "Wrote it."
    )
    bad = Inspection(
        Report(items=[Item(requirement="r", status="contradicted", evidence="e")]),
        1,
        1,
    )

    run_turn(
        alone(agent),
        "go",
        Workbench(tmp_path, ScriptedInspector([bad]), KarenPrinter()),
    )

    assert "[karen] no: 1 of 1 point failed\n        contradicted: r | e\n" in (
        capsys.readouterr().out
    )


def test_a_turn_that_changed_nothing_is_not_inspected(tmp_path: Path):
    agent = notes_agent(tmp_path, "Just an answer.")
    inspector = ScriptedInspector([])

    run_turn(alone(agent), "hi", Workbench(tmp_path, inspector, FakeVerdicts()))

    assert inspector.jobs == []


def test_files_that_were_there_before_the_message_are_not_reported(tmp_path: Path):
    (tmp_path / "old.txt").write_text("old")
    agent = notes_agent(
        tmp_path, call_tools(("write_note", {"name": "new.txt"})), "Done."
    )
    inspector = ScriptedInspector([GOOD])

    run_turn(alone(agent), "go", Workbench(tmp_path, inspector, FakeVerdicts()))

    assert [change.path for change in inspector.jobs[0].changes] == ["new.txt"]


def test_she_is_given_the_exchange_before_the_message_not_the_one_just_made(
    tmp_path: Path,
):
    agent = notes_agent(
        tmp_path,
        "First answer.",
        call_tools(("write_note", {"name": "a.txt"})),
        "Second answer.",
    )
    inspector = ScriptedInspector([GOOD])
    work = Workbench(tmp_path, inspector, FakeVerdicts())
    conversation = alone(agent)

    run_turn(conversation, "first", work)
    run_turn(conversation, "second", work)

    assert inspector.jobs[0].earlier == Exchange("first", "First answer.")
    assert inspector.jobs[0].answer == "Second answer."


def test_a_turn_stopped_at_the_step_limit_after_changing_a_file_is_not_checked(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
):
    writes = [call_tools(("write_note", {"name": "a.txt"})) for _ in range(5)]
    agent = notes_agent(tmp_path, *writes, max_steps=2)
    inspector = ScriptedInspector([])

    run_turn(alone(agent), "go", Workbench(tmp_path, inspector, KarenPrinter()))

    assert inspector.jobs == []
    out = capsys.readouterr().out
    assert out.endswith(
        "Stopped: step limit reached (raise it with --max-steps).\n"
        "[karen] not checked: the turn ended without an answer\n"
    )


def test_the_other_loop_is_still_told_the_question_and_answer_after_she_checks(
    tmp_path: Path,
):
    react = ScriptedModel([call_tools(("write_note", {"name": "a.txt"})), "Wrote it."])
    code = ScriptedModel([ends_normally("Noted.")])
    loops: dict[Mode, CompiledStateGraph] = {
        "react": build_agent(react, [writes_notes(tmp_path)], "p", FakeSave()),
        "codeact": build_code_agent(
            code, FakeCodeSession([]), FakeSearch(), CodePrinter(), "p", FakeSave()
        ),
    }
    conversation = Conversation(loops, ScriptedModel(["tools", "code"]))
    work = Workbench(tmp_path, ScriptedInspector([GOOD]), FakeVerdicts())

    run_turn(conversation, "write a note", work)
    run_turn(conversation, "thanks", work)

    assert [message.text for message in code.received[0][1:]] == [
        "write a note",
        "Wrote it.",
        "thanks",
    ]


def test_each_message_in_a_chat_is_inspected_for_its_own_changes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    agent = notes_agent(
        tmp_path,
        call_tools(("write_note", {"name": "a.txt"})),
        "One.",
        call_tools(("write_note", {"name": "b.txt"})),
        "Two.",
    )
    inspector = ScriptedInspector([GOOD, GOOD])
    type_lines(monkeypatch, ["first", "second"])

    chat(alone(agent), Workbench(tmp_path, inspector, FakeVerdicts()))

    assert [[change.path for change in job.changes] for job in inspector.jobs] == [
        ["a.txt"],
        ["b.txt"],
    ]


def test_ctrl_c_during_an_inspection_ends_the_turn(tmp_path: Path):
    class Interrupted:
        def inspect(self, job: Job) -> Inspection:
            raise KeyboardInterrupt

    agent = notes_agent(
        tmp_path, call_tools(("write_note", {"name": "a.txt"})), "Wrote it."
    )

    with pytest.raises(KeyboardInterrupt):
        run_turn(alone(agent), "go", Workbench(tmp_path, Interrupted(), FakeVerdicts()))


def test_a_turn_that_ends_with_a_blank_reply_after_changing_a_file_is_not_checked(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
):
    agent = notes_agent(tmp_path, call_tools(("write_note", {"name": "a.txt"})), "  ")
    inspector = ScriptedInspector([])

    run_turn(alone(agent), "go", Workbench(tmp_path, inspector, KarenPrinter()))

    assert inspector.jobs == []
    assert capsys.readouterr().out.endswith(
        "[karen] not checked: the turn ended without an answer\n"
    )
