from pathlib import Path

import pytest
from langchain_core.messages import (
    AIMessage,
    HumanMessage,
    SystemMessage,
    ToolMessage,
)
from langchain_core.runnables import RunnableConfig
from langchain_core.tools import tool

from mini_harness.agent.graph import build_agent
from mini_harness.agent.steps import RESULT_LIMIT, cut, shorten
from mini_harness.tools.errors import ToolError
from mini_harness.tools.filesystem.tools import filesystem_tools
from mini_harness.workspace.outputs import OutputStore
from mini_harness.workspace.paths import Workspace
from tests.fakes import FakeSave, ScriptedModel, call_tools, finished_with

CONFIG: RunnableConfig = {"configurable": {"thread_id": "test"}}


def ask(agent, text: str):
    return agent.invoke({"messages": [HumanMessage(text)]}, CONFIG)


def test_direct_answer_ends_turn():
    model = ScriptedModel(["hi"])
    agent = build_agent(model, [], "be brief", FakeSave())

    state = ask(agent, "hello")

    assert state["messages"][-1].content == "hi"
    assert len(model.received) == 1


def test_system_prompt_is_sent_first_and_not_stored():
    model = ScriptedModel(["hi"])
    agent = build_agent(model, [], "be brief", FakeSave())

    state = ask(agent, "hello")

    assert model.received[0][0] == SystemMessage("be brief")
    assert not any(isinstance(m, SystemMessage) for m in state["messages"])


def test_memory_across_turns():
    model = ScriptedModel(["first answer", "second answer"])
    agent = build_agent(model, [], "be brief", FakeSave())

    ask(agent, "first question")
    ask(agent, "second question")

    second_input = [m.content for m in model.received[1]]
    assert "first question" in second_input
    assert "first answer" in second_input
    assert "second question" in second_input


# --- tools ---


@tool
def echo(text: str) -> str:
    """Return the text."""
    return text


@tool
def fail() -> str:
    """Always fails with an error the model should see."""
    raise ToolError("it went wrong")


@tool
def repeat(text: str, times: int) -> str:
    """Return the text several times."""
    return text * times


@tool
def broken() -> str:
    """Has a bug."""
    return {}["missing"]


@tool
def flood() -> str:
    """Return far too much text."""
    return "start" + "x" * 50_000 + "end"


@tool
def numbered_lines() -> str:
    """Return 10,000 numbered lines."""
    return "\n".join(f"line {number}" for number in range(1, 10_001))


TOOLS = [echo, fail, repeat, broken, flood, numbered_lines]


def tool_results(state) -> list[ToolMessage]:
    return [m for m in state["messages"] if isinstance(m, ToolMessage)]


def test_tool_result_goes_back_to_the_model():
    model = ScriptedModel([call_tools(("echo", {"text": "hi"})), "done"])
    agent = build_agent(model, TOOLS, "be brief", FakeSave())

    ask(agent, "go")

    last_input = model.received[1][-1]
    assert isinstance(last_input, ToolMessage)
    assert last_input.content == "hi"
    assert last_input.tool_call_id == "call-1"


def test_calls_run_in_order():
    model = ScriptedModel(
        [call_tools(("echo", {"text": "first"}), ("echo", {"text": "second"})), "done"]
    )
    agent = build_agent(model, TOOLS, "be brief", FakeSave())

    state = ask(agent, "go")

    assert [m.content for m in tool_results(state)] == ["first", "second"]
    assert [m.tool_call_id for m in tool_results(state)] == ["call-1", "call-2"]


def test_model_recovers_from_a_tool_error():
    model = ScriptedModel([call_tools(("fail", {})), "sorry"])
    agent = build_agent(model, TOOLS, "be brief", FakeSave())

    state = ask(agent, "go")

    [result] = tool_results(state)
    assert result.status == "error"
    assert result.content == "it went wrong"
    assert state["messages"][-1].content == "sorry"


def test_unknown_tool():
    model = ScriptedModel([call_tools(("nope", {})), "ok"])
    agent = build_agent(model, TOOLS, "be brief", FakeSave())

    state = ask(agent, "go")

    [result] = tool_results(state)
    assert result.status == "error"
    assert result.tool_call_id == "call-1"
    assert "nope" in result.text
    assert "echo" in result.text


def test_arguments_fail_validation():
    model = ScriptedModel([call_tools(("repeat", {"text": "a", "times": "x"})), "ok"])
    agent = build_agent(model, TOOLS, "be brief", FakeSave())

    state = ask(agent, "go")

    [result] = tool_results(state)
    assert result.status == "error"
    assert result.tool_call_id == "call-1"
    assert "times" in result.text
    assert "pydantic.dev" not in result.text


def test_malformed_json_arguments():
    bad_call = AIMessage(
        "",
        invalid_tool_calls=[
            {
                "type": "invalid_tool_call",
                "name": "echo",
                "args": '{"text": ',
                "id": "bad-1",
                "error": "bad json",
            }
        ],
        response_metadata=finished_with("tool_calls"),
    )
    model = ScriptedModel([bad_call, "ok"])
    agent = build_agent(model, TOOLS, "be brief", FakeSave())

    state = ask(agent, "go")

    [result] = tool_results(state)
    assert result.status == "error"
    assert result.tool_call_id == "bad-1"
    assert "JSON" in result.text


def sent_calls(state) -> list:
    """The tool calls, valid and malformed, that the model's replies asked for."""
    return [
        call
        for m in state["messages"]
        if isinstance(m, AIMessage)
        for call in [*m.tool_calls, *m.invalid_tool_calls]
    ]


def test_calls_without_an_id_get_distinct_ids_that_their_results_share():
    without_ids = AIMessage(
        "",
        tool_calls=[
            {"type": "tool_call", "name": "echo", "args": {"text": t}, "id": None}
            for t in ("a", "b")
        ],
        response_metadata=finished_with("tool_calls"),
    )
    agent = build_agent(
        ScriptedModel([without_ids, "ok"]), TOOLS, "be brief", FakeSave()
    )

    state = ask(agent, "go")

    ids = [call["id"] for call in sent_calls(state)]
    assert all(ids)
    assert len(set(ids)) == 2
    assert [m.tool_call_id for m in tool_results(state)] == ids
    assert [m.content for m in tool_results(state)] == ["a", "b"]


def test_malformed_call_without_name_or_id_gets_both_and_a_result():
    bad_call = AIMessage(
        "",
        invalid_tool_calls=[
            {
                "type": "invalid_tool_call",
                "name": None,
                "args": None,
                "id": None,
                "error": "bad",
            }
        ],
        response_metadata=finished_with("tool_calls"),
    )
    agent = build_agent(ScriptedModel([bad_call, "ok"]), TOOLS, "be brief", FakeSave())

    state = ask(agent, "go")

    [call] = sent_calls(state)
    assert call["id"]
    assert call["name"]
    [result] = tool_results(state)
    assert result.status == "error"
    assert result.tool_call_id == call["id"]


def test_valid_calls_get_results_before_malformed_ones():
    mixed = AIMessage(
        "",
        tool_calls=[
            {"type": "tool_call", "name": "echo", "args": {"text": "a"}, "id": "ok-1"}
        ],
        invalid_tool_calls=[
            {
                "type": "invalid_tool_call",
                "name": "echo",
                "args": "{",
                "id": "bad-1",
                "error": "bad",
            }
        ],
        response_metadata=finished_with("tool_calls"),
    )
    agent = build_agent(ScriptedModel([mixed, "ok"]), TOOLS, "be brief", FakeSave())

    state = ask(agent, "go")

    assert [m.tool_call_id for m in tool_results(state)] == ["ok-1", "bad-1"]


def test_calls_in_a_reply_cut_off_by_the_output_limit_are_not_run(tmp_path: Path):
    (tmp_path / "notes.txt").write_text("keep me")
    cut_off = AIMessage(
        "",
        tool_calls=[
            {
                "type": "tool_call",
                "name": "write_file",
                "args": {"path": "notes.txt", "content": "half of the new te"},
                "id": "ok-1",
            }
        ],
        invalid_tool_calls=[
            {
                "type": "invalid_tool_call",
                "name": "write_file",
                "args": '{"path": "other.txt", "con',
                "id": "bad-1",
                "error": "bad",
            }
        ],
        response_metadata={"finish_reason": "length"},
    )
    model = ScriptedModel([cut_off, "ok"])
    agent = build_agent(
        model, filesystem_tools(Workspace(tmp_path)), "be brief", FakeSave()
    )

    state = ask(agent, "go")

    assert (tmp_path / "notes.txt").read_text() == "keep me"
    assert not (tmp_path / "other.txt").exists()
    results = tool_results(state)
    assert [m.tool_call_id for m in results] == ["ok-1", "bad-1"]
    for result in results:
        assert result.status == "error"
        assert "cut off" in result.text
        assert "nothing was run" in result.text


def write_calls_reply(finish_reason: str | None) -> AIMessage:
    """A reply asking for a valid write and a malformed one, ended for this reason."""
    return AIMessage(
        "",
        tool_calls=[
            {
                "type": "tool_call",
                "name": "write_file",
                "args": {"path": "new.txt", "content": "text"},
                "id": "ok-1",
            }
        ],
        invalid_tool_calls=[
            {
                "type": "invalid_tool_call",
                "name": "write_file",
                "args": '{"path": "other.txt", "con',
                "id": "bad-1",
                "error": "bad",
            }
        ],
        response_metadata={} if finish_reason is None else finished_with(finish_reason),
    )


@pytest.mark.parametrize("reason", [None, "error", "content_filter", "mystery"])
def test_calls_in_a_reply_that_ended_unexpectedly_are_not_run(
    reason: str | None, tmp_path: Path
):
    model = ScriptedModel([write_calls_reply(reason), "ok"])
    agent = build_agent(
        model, filesystem_tools(Workspace(tmp_path)), "be brief", FakeSave()
    )

    state = ask(agent, "go")

    assert list(tmp_path.iterdir()) == []
    results = tool_results(state)
    assert [m.tool_call_id for m in results] == ["ok-1", "bad-1"]
    for result in results:
        assert result.status == "error"
        assert f"finish reason: {reason}" in result.text
        assert "nothing was run" in result.text


def test_calls_in_a_reply_that_ended_with_stop_are_run(tmp_path: Path):
    model = ScriptedModel([write_calls_reply("stop"), "ok"])
    agent = build_agent(
        model, filesystem_tools(Workspace(tmp_path)), "be brief", FakeSave()
    )

    state = ask(agent, "go")

    assert (tmp_path / "new.txt").read_text() == "text"
    assert [m.status for m in tool_results(state)] == ["success", "error"]
    assert "JSON" in tool_results(state)[1].text


# --- lone surrogates ---


@tool
def lone_surrogate() -> str:
    """Return text holding a lone surrogate."""
    return "result \ud800 end"


@tool
def lone_surrogate_error() -> str:
    """Fail with a message holding a lone surrogate."""
    raise ToolError("failed \udc00 end")


def strings_in(value) -> list[str]:
    """Every string in a nested structure, dict keys included."""
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        return [s for item in value.items() for part in item for s in strings_in(part)]
    if isinstance(value, list):
        return [s for part in value for s in strings_in(part)]
    return []


def assert_stored_as_valid_utf8(state) -> None:
    for message in state["messages"]:
        for text in strings_in(message.model_dump()):
            text.encode("utf-8")  # strict: raises on a lone surrogate


def test_lone_surrogates_in_a_reply_and_its_results_are_not_stored():
    dirty = AIMessage(
        [{"type": "text", "text": "thinking \ud800"}],
        tool_calls=[
            {
                "type": "tool_call",
                "name": "echo",
                "args": {"text": "a\ud800", "extra": {"k\udc00": ["b\ud83d"]}},
                "id": "ok\ud800",
            },
            {"type": "tool_call", "name": "lone_surrogate", "args": {}, "id": "ok-2"},
            {
                "type": "tool_call",
                "name": "lone_surrogate_error",
                "args": {},
                "id": "3",
            },
            {"type": "tool_call", "name": "nope\ud800", "args": {}, "id": "ok-4"},
        ],
        invalid_tool_calls=[
            {
                "type": "invalid_tool_call",
                "name": "echo\ud800",
                "args": '{"text": "\ud800',
                "id": "bad\ud800",
                "error": "bad \ud800",
            }
        ],
        response_metadata=finished_with("tool_calls"),
    )
    tools = [echo, lone_surrogate, lone_surrogate_error]
    agent = build_agent(
        ScriptedModel([dirty, "fine \ud800"]), tools, "be brief", FakeSave()
    )

    state = ask(agent, "go")

    assert_stored_as_valid_utf8(state)
    assert state["messages"][1].content[0]["text"] == "thinking \ufffd"
    assert [m.text for m in tool_results(state)][:3] == [
        "a\ufffd",
        "result \ufffd end",
        "failed \ufffd end",
    ]
    assert tool_results(state)[0].tool_call_id == "ok\ufffd"
    assert state["messages"][-1].content == "fine \ufffd"


def test_lone_surrogates_in_reasoning_and_metadata_are_not_stored():
    dirty = AIMessage(
        "answer",
        additional_kwargs={
            "reasoning_content": "thinking \ud800",
            "reasoning_details": [
                {
                    "type": "reasoning.text",
                    "text": "a\udc00",
                    "extra": {"k\ud800": ["\ud83d"]},
                }
            ],
        },
        response_metadata={
            **finished_with("stop"),
            "logprobs": {"content": [{"token": "\ud800", "top_logprobs": []}]},
        },
    )
    agent = build_agent(ScriptedModel([dirty]), [], "be brief", FakeSave())

    state = ask(agent, "go")

    assert_stored_as_valid_utf8(state)
    reply = state["messages"][-1]
    assert reply.additional_kwargs["reasoning_content"] == "thinking \ufffd"
    [detail] = reply.additional_kwargs["reasoning_details"]
    assert detail["text"] == "a\ufffd"
    assert detail["extra"] == {"k\ufffd": ["\ufffd"]}
    assert reply.response_metadata["logprobs"]["content"][0]["token"] == "\ufffd"


def test_bug_in_a_tool_propagates():
    model = ScriptedModel([call_tools(("broken", {})), "never reached"])
    agent = build_agent(model, TOOLS, "be brief", FakeSave())

    with pytest.raises(KeyError):
        ask(agent, "go")


def test_step_limit_stops_after_tool_results():
    model = ScriptedModel([call_tools(("echo", {"text": "again"})) for _ in range(5)])
    agent = build_agent(model, TOOLS, "be brief", FakeSave(), max_steps=2)

    state = ask(agent, "go")

    assert len(model.received) == 2
    assert isinstance(state["messages"][-1], ToolMessage)


def test_step_limit_resets_each_message():
    model = ScriptedModel(
        [
            call_tools(("echo", {"text": "a"})),
            "first done",
            call_tools(("echo", {"text": "b"})),
            "second done",
        ]
    )
    agent = build_agent(model, TOOLS, "be brief", FakeSave(), max_steps=2)

    ask(agent, "one")
    state = ask(agent, "two")

    assert state["messages"][-1].content == "second done"


def test_endless_calls_stop_at_the_default_step_limit_without_a_graph_error():
    model = ScriptedModel([call_tools(("echo", {"text": "again"})) for _ in range(40)])
    agent = build_agent(model, TOOLS, "be brief", FakeSave())

    state = ask(agent, "go")

    assert len(model.received) == 30
    assert isinstance(state["messages"][-1], ToolMessage)


def test_long_result_is_shortened():
    model = ScriptedModel([call_tools(("flood", {})), "ok"])
    agent = build_agent(model, TOOLS, "be brief", FakeSave())

    state = ask(agent, "go")

    [result] = tool_results(state)
    assert 20_000 <= len(result.text) < 20_200
    assert result.text.startswith("start")
    assert result.text.endswith("end")
    assert "cut" in result.text


def test_shorten_leaves_short_text_alone():
    assert shorten("short", limit=10) == "short"


def test_shorten_cuts_the_middle_and_says_so():
    text = "A" * 100 + "B" * 100

    short = shorten(text, limit=40)

    assert short.startswith("A" * 20)
    assert short.endswith("B" * 20)
    assert "160 characters cut" in short


def test_shorten_names_the_file_when_it_is_given_one():
    short = shorten("A" * 100 + "B" * 100, 40, "saved/1.txt")

    assert "[160 characters cut; saved in saved/1.txt]" in short
    assert "full text" not in short


# --- long results are saved ---

FLOOD = "start" + "x" * 50_000 + "end"


def test_a_long_result_is_saved_whole_and_the_message_names_the_file():
    model = ScriptedModel([call_tools(("flood", {})), "ok"])
    save = FakeSave()
    agent = build_agent(model, TOOLS, "be brief", save)

    state = ask(agent, "go")

    [result] = tool_results(state)
    assert save.texts == [FLOOD]
    assert result.text == (
        f"{FLOOD[:10_000]}\n"
        "... [30,008 characters cut; saved in saved/1.txt] ...\n"
        f"{FLOOD[-10_000:]}"
    )


@pytest.mark.parametrize("size", [0, 5, 20_000])
def test_a_result_that_fits_is_unchanged_and_saves_nothing(size: int):
    model = ScriptedModel([call_tools(("repeat", {"text": "x", "times": size})), "ok"])
    save = FakeSave()
    agent = build_agent(model, TOOLS, "be brief", save)

    state = ask(agent, "go")

    assert tool_results(state)[0].text == "x" * size
    assert save.texts == []


def test_one_character_over_the_limit_is_saved():
    model = ScriptedModel(
        [call_tools(("repeat", {"text": "x", "times": 20_001})), "ok"]
    )
    save = FakeSave()
    agent = build_agent(model, TOOLS, "be brief", save)

    ask(agent, "go")

    assert save.texts == ["x" * 20_001]


def test_each_long_result_is_saved_on_its_own():
    model = ScriptedModel([call_tools(("flood", {}), ("flood", {})), "ok"])
    save = FakeSave()
    agent = build_agent(model, TOOLS, "be brief", save)

    state = ask(agent, "go")

    assert [m.text.count("saved/") for m in tool_results(state)] == [1, 1]
    assert "saved/1.txt" in tool_results(state)[0].text
    assert "saved/2.txt" in tool_results(state)[1].text


def test_when_saving_fails_the_result_is_cut_as_before_without_a_path():
    model = ScriptedModel([call_tools(("flood", {})), "ok"])
    save = FakeSave(error=OSError("disk full"))
    agent = build_agent(model, TOOLS, "be brief", save)

    state = ask(agent, "go")

    [result] = tool_results(state)
    assert result.text == shorten(FLOOD, RESULT_LIMIT)
    assert "saved in" not in result.text


def test_an_error_result_that_is_long_is_saved_too():
    @tool
    def fail_loudly() -> str:
        """Always fails with a long message."""
        raise ToolError("x" * 30_000)

    model = ScriptedModel([call_tools(("fail_loudly", {})), "ok"])
    save = FakeSave()
    agent = build_agent(model, [fail_loudly], "be brief", save)

    state = ask(agent, "go")

    assert save.texts == ["x" * 30_000]
    assert tool_results(state)[0].status == "error"


def test_the_saved_text_is_the_cleaned_text_the_model_is_shown():
    @tool
    def bad_text() -> str:
        """Return a lone surrogate in a long text."""
        return "a\ud800b" + "x" * 30_000

    model = ScriptedModel([call_tools(("bad_text", {})), "ok"])
    save = FakeSave()
    agent = build_agent(model, [bad_text], "be brief", save)

    state = ask(agent, "go")

    assert save.texts == ["a\ufffdb" + "x" * 30_000]
    assert tool_results(state)[0].text.startswith("a\ufffdb")
    save.texts[0].encode("utf-8")


def test_cut_leaves_short_text_alone_and_saves_nothing():
    save = FakeSave()

    assert cut("short", 10, save) == "short"
    assert save.texts == []


def test_cut_keeps_both_ends_and_names_the_file():
    save = FakeSave()
    text = "A" * 100 + "B" * 100

    result = cut(text, 40, save)

    assert result == (
        "A" * 20 + "\n... [160 characters cut; saved in saved/1.txt] ...\n" + "B" * 20
    )
    assert save.texts == [text]


def test_the_model_can_read_a_saved_result_in_parts_without_running_it_again(
    tmp_path: Path,
):
    workspace = Workspace(tmp_path)
    tools = [numbered_lines, *filesystem_tools(workspace)]
    path = ".mini-harness/outputs/1.txt"
    model = ScriptedModel(
        [
            call_tools(("numbered_lines", {})),
            call_tools(
                ("read_file", {"path": path, "start_line": 5_000, "max_lines": 2})
            ),
            "found it",
        ]
    )
    agent = build_agent(model, tools, "be brief", OutputStore(workspace).save)

    state = ask(agent, "go")

    first, second = tool_results(state)
    assert f"saved in {path}" in first.text
    assert second.text == (
        "line 5000\nline 5001\n"
        "[lines 5,000 to 5,001 of 10,000; go on with start_line=5002]"
    )
