from pathlib import Path

import pytest
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_core.runnables import RunnableConfig

from mini_harness.agent.steps import CUT_OFF
from mini_harness.codeact.blocks import EMPTY_REPLY, NOT_MARKED
from mini_harness.codeact.graph import build_code_agent
from mini_harness.codeact.observation import is_observation
from mini_harness.sandbox.base import CodeResult, SearchReply
from mini_harness.tools.filesystem.tools import filesystem_tools
from mini_harness.workspace.outputs import OutputStore
from mini_harness.workspace.paths import Workspace
from tests.fakes import (
    FakeCodeSession,
    FakeProgress,
    FakeSave,
    FakeSearch,
    ScriptedModel,
    ends_normally,
    finished_with,
)

CONFIG: RunnableConfig = {"configurable": {"thread_id": "test"}}
NOTHING = CodeResult("", "", None, None)


def answers(final: str, stdout: str = "") -> CodeResult:
    """The result of a block that called FINAL."""
    return CodeResult(stdout, "", None, final)


def ask(agent, text: str):
    return agent.invoke({"messages": [HumanMessage(text)]}, CONFIG)


def run_block(code: str, why: str = "To see.") -> AIMessage:
    """A reply that asks for one Python block to be run."""
    return ends_normally(f"{why}\n```python run\n{code}\n```")


def observations(state) -> list[str]:
    return [m.text for m in state["messages"] if is_observation(m)]


def test_a_reply_without_a_block_ends_the_turn():
    model = ScriptedModel([ends_normally("hi")])
    session = FakeCodeSession([])
    agent = build_code_agent(
        model, session, FakeSearch(), FakeProgress(), "be brief", FakeSave()
    )

    state = ask(agent, "hello")

    assert state["messages"][-1].content == "hi"
    assert len(model.received) == 1
    assert session.runs == []


def test_the_prompt_is_sent_first_and_not_stored():
    model = ScriptedModel([ends_normally("hi")])
    agent = build_code_agent(
        model, FakeCodeSession([]), FakeSearch(), FakeProgress(), "be brief", FakeSave()
    )

    state = ask(agent, "hello")

    assert model.received[0][0] == SystemMessage("be brief")
    assert not any(isinstance(m, SystemMessage) for m in state["messages"])


def test_a_block_is_run_and_its_output_goes_back_to_the_model():
    model = ScriptedModel([run_block("print(2**10)"), ends_normally("It is 1024.")])
    session = FakeCodeSession([CodeResult("1024\n", "", None, None)])
    agent = build_code_agent(
        model, session, FakeSearch(), FakeProgress(), "be brief", FakeSave()
    )

    state = ask(agent, "compute")

    assert session.runs == [("python", "print(2**10)")]
    sent_back = model.received[1][-1]
    assert isinstance(sent_back, HumanMessage)
    assert "<stdout>1024\n</stdout>" in sent_back.text
    assert state["messages"][-1].content == "It is 1024."


def test_the_time_limit_in_the_fence_reaches_the_session():
    reply = ends_normally(
        "Slow.\n```bash run timeout=300\nsleep 200\n```\n```bash run\nls\n```"
    )
    model = ScriptedModel([reply, ends_normally("ok")])
    session = FakeCodeSession([NOTHING, NOTHING])
    agent = build_code_agent(
        model, session, FakeSearch(), FakeProgress(), "be brief", FakeSave()
    )

    ask(agent, "wait")

    assert session.runs == [("bash", "sleep 200"), ("bash", "ls")]
    assert session.timeouts == [300, 60]


def test_a_traceback_goes_back_to_the_model():
    traceback = "Traceback (most recent call last):\nZeroDivisionError"
    model = ScriptedModel([run_block("1/0"), ends_normally("Fixed.")])
    session = FakeCodeSession([CodeResult("", "", traceback, None)])
    agent = build_code_agent(
        model, session, FakeSearch(), FakeProgress(), "be brief", FakeSave()
    )

    ask(agent, "divide")

    assert f"<exception>{traceback}</exception>" in str(model.received[1][-1].content)


def test_several_blocks_in_a_reply_run_in_order_and_come_back_together():
    reply = ends_normally(
        "```python run\na = 1\n```\nThen:\n```python run\nprint(a)\n```"
    )
    model = ScriptedModel([reply, ends_normally("done")])
    session = FakeCodeSession([NOTHING, CodeResult("1\n", "", None, None)])
    agent = build_code_agent(
        model, session, FakeSearch(), FakeProgress(), "be brief", FakeSave()
    )

    state = ask(agent, "go")

    assert [code for _, code in session.runs] == ["a = 1", "print(a)"]
    [together] = observations(state)
    assert together.count("<execution>") == 2


def test_a_block_with_a_problem_is_not_run_and_the_model_is_told():
    reply = ends_normally("Try:\n```python run\nprint(1)")
    model = ScriptedModel([reply, ends_normally("Sorry.")])
    session = FakeCodeSession([])
    agent = build_code_agent(
        model, session, FakeSearch(), FakeProgress(), "be brief", FakeSave()
    )

    state = ask(agent, "go")

    assert session.runs == []
    [told] = observations(state)
    assert "not closed" in told


def test_a_reply_cut_off_by_the_output_limit_runs_nothing():
    cut_off = AIMessage(
        "Let me:\n```python run\nprint(1)\n```",
        response_metadata=finished_with("length"),
    )
    model = ScriptedModel([cut_off, ends_normally("In pieces then.")])
    session = FakeCodeSession([])
    agent = build_code_agent(
        model, session, FakeSearch(), FakeProgress(), "be brief", FakeSave()
    )

    state = ask(agent, "go")

    assert session.runs == []
    assert CUT_OFF in observations(state)[0]


def test_a_reply_that_ended_unexpectedly_runs_nothing():
    odd = AIMessage(
        "```python run\nprint(1)\n```", response_metadata=finished_with("error")
    )
    model = ScriptedModel([odd, ends_normally("ok")])
    session = FakeCodeSession([])
    agent = build_code_agent(
        model, session, FakeSearch(), FakeProgress(), "be brief", FakeSave()
    )

    state = ask(agent, "go")

    assert session.runs == []
    assert "finish reason: error" in observations(state)[0]


def test_a_cut_off_reply_without_a_block_just_ends_the_turn():
    cut_off = AIMessage("An answer that", response_metadata=finished_with("length"))
    model = ScriptedModel([cut_off])
    agent = build_code_agent(
        model, FakeCodeSession([]), FakeSearch(), FakeProgress(), "be brief", FakeSave()
    )

    state = ask(agent, "go")

    assert state["messages"][-1].content == "An answer that"
    assert len(model.received) == 1


def test_the_step_limit_counts_replies_not_observations():
    model = ScriptedModel([run_block("pass") for _ in range(5)])
    session = FakeCodeSession([NOTHING] * 5)
    agent = build_code_agent(
        model,
        session,
        FakeSearch(),
        FakeProgress(),
        "be brief",
        FakeSave(),
        max_steps=3,
    )

    state = ask(agent, "loop")

    assert len(model.received) == 3
    assert len(session.runs) == 3
    assert is_observation(state["messages"][-1])


def test_a_new_question_starts_a_new_count():
    model = ScriptedModel([run_block("pass") for _ in range(4)])
    session = FakeCodeSession([NOTHING] * 4)
    agent = build_code_agent(
        model,
        session,
        FakeSearch(),
        FakeProgress(),
        "be brief",
        FakeSave(),
        max_steps=2,
    )

    ask(agent, "first")
    ask(agent, "second")

    assert len(model.received) == 4


# --- progress ---


def test_progress_is_told_about_each_block_and_its_result():
    result = CodeResult("1\n", "", None, None)
    model = ScriptedModel([run_block("print(1)"), ends_normally("ok")])
    progress = FakeProgress()
    agent = build_code_agent(
        model, FakeCodeSession([result]), FakeSearch(), progress, "be brief", FakeSave()
    )

    ask(agent, "go")

    assert progress.events == [
        ("started", "python", "print(1)"),
        ("finished", result),
    ]


def test_the_code_can_search_and_each_query_is_shown_between_start_and_finish():
    result = CodeResult("1\n", "", None, None)
    page = {"title": "T", "url": "https://t.test", "content": "c"}
    client = FakeSearch({"results": [page]})
    session = FakeCodeSession([result], searches=[("first", 3), ("second", 5)])
    progress = FakeProgress()
    model = ScriptedModel([run_block("print(1)"), ends_normally("ok")])
    agent = build_code_agent(model, session, client, progress, "be brief", FakeSave())

    ask(agent, "go")

    assert client.searches == [("first", 3), ("second", 5)]
    assert session.replies == [SearchReply([page])] * 2
    assert progress.events == [
        ("started", "python", "print(1)"),
        ("searched", "first"),
        ("searched", "second"),
        ("finished", result),
    ]


def test_each_block_gets_its_own_twenty_searches():
    reply = ends_normally("Two.\n```python run\npass\n```\n```python run\npass\n```")
    session = FakeCodeSession([NOTHING, NOTHING], searches=[("q", 5)] * 20)
    client = FakeSearch()
    agent = build_code_agent(
        ScriptedModel([reply, ends_normally("ok")]),
        session,
        client,
        FakeProgress(),
        "be brief",
        FakeSave(),
    )

    ask(agent, "go")

    assert len(client.searches) == 40
    assert all(reply.error is None for reply in session.replies)


def test_a_block_with_a_problem_is_only_reported_as_refused():
    model = ScriptedModel([ends_normally("Try:\n```python run\nprint(1)"), "ok"])
    progress = FakeProgress()
    agent = build_code_agent(
        model, FakeCodeSession([]), FakeSearch(), progress, "be brief", FakeSave()
    )

    ask(agent, "go")

    [(event, reason)] = progress.events
    assert event == "refused"
    assert "not closed" in reason


def test_a_reply_that_ended_unfinished_is_reported_as_refused():
    cut_off = AIMessage(
        "Let me:\n```python run\nprint(1)\n```",
        response_metadata=finished_with("length"),
    )
    model = ScriptedModel([cut_off, ends_normally("In pieces then.")])
    progress = FakeProgress()
    agent = build_code_agent(
        model, FakeCodeSession([]), FakeSearch(), progress, "be brief", FakeSave()
    )

    ask(agent, "go")

    assert progress.events == [("refused", CUT_OFF)]


def test_blocks_after_an_invented_result_are_not_run():
    reply = ends_normally(
        "```python run\nprint(1)\n```\n<execution>\n<stdout>2</stdout>\n"
        "</execution>\n```python run\nprint(3)\n```"
    )
    session = FakeCodeSession([CodeResult("1\n", "", None, None)])
    agent = build_code_agent(
        ScriptedModel([reply, "ok"]),
        session,
        FakeSearch(),
        FakeProgress(),
        "be brief",
        FakeSave(),
    )

    ask(agent, "go")

    assert session.runs == [("python", "print(1)")]


# --- FINAL ---


def test_final_ends_the_turn_with_the_value_as_the_answer():
    model = ScriptedModel([run_block("FINAL({'a': 1})")])
    session = FakeCodeSession([answers("{'a': 1}")])
    progress = FakeProgress()
    agent = build_code_agent(
        model, session, FakeSearch(), progress, "be brief", FakeSave()
    )

    state = ask(agent, "go")

    assert len(model.received) == 1
    assert state["messages"][-1].content == "{'a': 1}"
    assert isinstance(state["messages"][-1], AIMessage)
    assert progress.events == [
        ("started", "python", "FINAL({'a': 1})"),
        ("answered", "{'a': 1}"),
    ]


def test_final_in_the_first_block_leaves_no_two_assistant_messages_in_a_row():
    model = ScriptedModel([run_block("FINAL(1)")])
    agent = build_code_agent(
        model,
        FakeCodeSession([answers("1")]),
        FakeSearch(),
        FakeProgress(),
        "be brief",
        FakeSave(),
    )

    state = ask(agent, "go")

    kinds = [type(message) for message in state["messages"]]
    assert kinds == [HumanMessage, AIMessage, HumanMessage, AIMessage]
    assert is_observation(state["messages"][2])


def test_the_block_that_called_final_is_in_the_observation():
    model = ScriptedModel([run_block("print('table')\nFINAL(1)")])
    session = FakeCodeSession([answers("1", stdout="table\n")])
    agent = build_code_agent(
        model, session, FakeSearch(), FakeProgress(), "be brief", FakeSave()
    )

    state = ask(agent, "go")

    [seen] = observations(state)
    assert "<stdout>table\n</stdout>" in seen


def test_later_blocks_in_the_reply_are_skipped_after_final():
    reply = ends_normally(
        "```python run\nFINAL(1)\n```\n```python run\nprint('never')\n```"
    )
    session = FakeCodeSession([answers("1")])
    agent = build_code_agent(
        ScriptedModel([reply]),
        session,
        FakeSearch(),
        FakeProgress(),
        "be brief",
        FakeSave(),
    )

    ask(agent, "go")

    assert session.runs == [("python", "FINAL(1)")]


def test_blocks_before_the_final_block_still_run_and_are_reported():
    reply = ends_normally("```python run\nx = 1\n```\n```python run\nFINAL(x)\n```")
    session = FakeCodeSession([NOTHING, answers("1")])
    agent = build_code_agent(
        ScriptedModel([reply]),
        session,
        FakeSearch(),
        FakeProgress(),
        "be brief",
        FakeSave(),
    )

    state = ask(agent, "go")

    [seen] = observations(state)
    assert seen.count("<execution>") == 2


def test_text_printed_by_the_final_block_is_shown_above_the_answer():
    model = ScriptedModel([run_block("print('table')\nFINAL('answer')")])
    session = FakeCodeSession([answers("answer", stdout="table")])
    progress = FakeProgress()
    agent = build_code_agent(
        model, session, FakeSearch(), progress, "be brief", FakeSave()
    )

    state = ask(agent, "go")

    assert ("answered", "table\nanswer") in progress.events
    assert state["messages"][-1].content == "table\nanswer"


def test_one_newline_separates_printed_text_that_already_ends_a_line():
    model = ScriptedModel([run_block("print('table')\nFINAL('answer')")])
    session = FakeCodeSession([answers("answer", stdout="table\n")])
    progress = FakeProgress()
    agent = build_code_agent(
        model, session, FakeSearch(), progress, "be brief", FakeSave()
    )

    ask(agent, "go")

    assert ("answered", "table\nanswer") in progress.events


def test_final_with_no_answer_after_printed_text_adds_no_blank_line():
    model = ScriptedModel([run_block("print('table')\nFINAL()")])
    session = FakeCodeSession([answers("", stdout="table\n")])
    progress = FakeProgress()
    agent = build_code_agent(
        model, session, FakeSearch(), progress, "be brief", FakeSave()
    )

    ask(agent, "go")

    assert ("answered", "table") in progress.events


def test_a_final_block_with_nothing_to_show_says_so():
    model = ScriptedModel([run_block("FINAL()")])
    session = FakeCodeSession([answers("", stdout="\n")])
    progress = FakeProgress()
    agent = build_code_agent(
        model, session, FakeSearch(), progress, "be brief", FakeSave()
    )

    state = ask(agent, "go")

    nothing = "(FINAL was called with no answer)"
    assert ("answered", nothing) in progress.events
    assert state["messages"][-1].content == nothing


def test_a_long_answer_is_shown_whole_and_stored_shortened():
    long_answer = "H" + "a" * 30_000 + "T"
    model = ScriptedModel([run_block("FINAL(...)")])
    session = FakeCodeSession([answers(long_answer)])
    progress = FakeProgress()
    agent = build_code_agent(
        model, session, FakeSearch(), progress, "be brief", FakeSave()
    )

    state = ask(agent, "go")

    assert ("answered", long_answer) in progress.events
    stored = state["messages"][-1].content
    assert len(stored) < 21_000
    assert stored.startswith("Haaa")
    assert stored.endswith("aaT")
    assert "characters cut" in stored


def test_final_at_the_step_limit_still_ends_the_turn_with_the_answer():
    model = ScriptedModel([run_block("FINAL(1)")])
    agent = build_code_agent(
        model,
        FakeCodeSession([answers("1")]),
        FakeSearch(),
        FakeProgress(),
        "be brief",
        FakeSave(),
        max_steps=1,
    )

    state = ask(agent, "go")

    assert state["messages"][-1].content == "1"


def test_a_new_question_after_final_works():
    model = ScriptedModel([run_block("FINAL(1)"), ends_normally("hi")])
    agent = build_code_agent(
        model,
        FakeCodeSession([answers("1")]),
        FakeSearch(),
        FakeProgress(),
        "be brief",
        FakeSave(),
    )

    ask(agent, "first")
    state = ask(agent, "second")

    assert state["messages"][-1].content == "hi"
    assert len(model.received) == 2


def test_a_run_block_inside_the_reasoning_is_never_run():
    reply = AIMessage(
        "All done.",
        additional_kwargs={"reasoning_content": "```python run\nprint(1)\n```"},
        response_metadata=finished_with("stop"),
    )
    session = FakeCodeSession([])
    agent = build_code_agent(
        ScriptedModel([reply]),
        session,
        FakeSearch(),
        FakeProgress(),
        "be brief",
        FakeSave(),
    )

    state = ask(agent, "go")

    assert session.runs == []
    assert state["messages"][-1].content == "All done."


# --- a reply that ends with a block that is not marked run ---


def unmarked(why: str = "Here it is.") -> AIMessage:
    """A reply that ends with a bash block that was forgotten to be marked run."""
    return ends_normally(f"{why}\n```bash\nls\n```")


def test_an_unmarked_block_after_code_was_run_is_refused_and_the_turn_goes_on():
    model = ScriptedModel([run_block("print(1)"), unmarked(), ends_normally("Done.")])
    session = FakeCodeSession([CodeResult("1\n", "", None, None)])
    progress = FakeProgress()
    agent = build_code_agent(
        model, session, FakeSearch(), progress, "be brief", FakeSave()
    )

    state = ask(agent, "go")

    assert session.runs == [("python", "print(1)")]  # the bash block was not run
    assert len(model.received) == 3
    assert state["messages"][-1].content == "Done."
    told = model.received[2][-1]
    assert is_observation(told)
    assert f"<exception>{NOT_MARKED}</exception>" in told.text
    assert progress.events[-1] == ("refused", NOT_MARKED)


def test_an_unmarked_block_in_the_first_reply_ends_the_turn_as_an_example():
    model = ScriptedModel([unmarked("Use it like this:")])
    session = FakeCodeSession([])
    progress = FakeProgress()
    agent = build_code_agent(
        model, session, FakeSearch(), progress, "be brief", FakeSave()
    )

    state = ask(agent, "how do I list files?")

    assert len(model.received) == 1
    assert session.runs == []
    assert progress.events == []
    assert state["messages"][-1].content == "Use it like this:\n```bash\nls\n```"


def test_a_second_unmarked_ending_in_a_row_ends_the_turn():
    model = ScriptedModel([run_block("pass"), unmarked(), unmarked("Again.")])
    session = FakeCodeSession([NOTHING])
    progress = FakeProgress()
    agent = build_code_agent(
        model, session, FakeSearch(), progress, "be brief", FakeSave()
    )

    state = ask(agent, "go")

    assert len(model.received) == 3
    assert [event for event in progress.events if event[0] == "refused"] == [
        ("refused", NOT_MARKED)
    ]
    assert state["messages"][-1].content == "Again.\n```bash\nls\n```"


def test_an_unmarked_ending_on_the_last_allowed_step_is_the_answer():
    model = ScriptedModel([run_block("pass"), unmarked("The command is:")])
    progress = FakeProgress()
    agent = build_code_agent(
        model,
        FakeCodeSession([NOTHING]),
        FakeSearch(),
        progress,
        "be brief",
        FakeSave(),
        max_steps=2,
    )

    state = ask(agent, "go")

    assert [event for event in progress.events if event[0] == "refused"] == []
    assert state["messages"][-1].content == "The command is:\n```bash\nls\n```"


def test_the_model_can_send_the_block_again_marked_run_after_the_note():
    again = ends_normally("Again.\n```bash run\nls\n```")
    model = ScriptedModel([run_block("pass"), unmarked(), again, ends_normally("ok")])
    session = FakeCodeSession([NOTHING, CodeResult("a.txt\n", "", None, None)])
    agent = build_code_agent(
        model, session, FakeSearch(), FakeProgress(), "be brief", FakeSave()
    )

    state = ask(agent, "go")

    assert session.runs == [("python", "pass"), ("bash", "ls")]
    assert state["messages"][-1].content == "ok"


def test_an_unmarked_block_followed_by_more_text_ends_the_turn():
    closing = ends_normally("Example:\n```bash\nls\n```\nThat lists files.")
    model = ScriptedModel([run_block("pass"), closing])
    agent = build_code_agent(
        model,
        FakeCodeSession([NOTHING]),
        FakeSearch(),
        FakeProgress(),
        "be brief",
        FakeSave(),
    )

    state = ask(agent, "go")

    assert len(model.received) == 2
    assert state["messages"][-1].content.endswith("That lists files.")


# --- an empty reply, or one that starts with an invented result ---

INVENTED_START = "<execution>\n<stdout>FAKE</stdout>\n</execution>"


def refusals(progress: FakeProgress) -> list[tuple]:
    return [event for event in progress.events if event[0] == "refused"]


def test_an_empty_first_reply_is_refused_once_and_the_turn_goes_on():
    model = ScriptedModel([ends_normally(""), ends_normally("Done.")])
    progress = FakeProgress()
    agent = build_code_agent(
        model, FakeCodeSession([]), FakeSearch(), progress, "be brief", FakeSave()
    )

    state = ask(agent, "go")

    assert len(model.received) == 2
    told = model.received[1][-1]
    assert is_observation(told)
    assert f"<exception>{EMPTY_REPLY}</exception>" in told.text
    assert refusals(progress) == [("refused", EMPTY_REPLY)]
    assert state["messages"][-1].content == "Done."


def test_a_reply_of_only_whitespace_is_refused_too():
    model = ScriptedModel([ends_normally(" \n "), ends_normally("Done.")])
    agent = build_code_agent(
        model, FakeCodeSession([]), FakeSearch(), FakeProgress(), "be brief", FakeSave()
    )

    state = ask(agent, "go")

    assert state["messages"][-1].content == "Done."


def test_a_second_empty_reply_in_a_row_ends_the_turn():
    model = ScriptedModel([ends_normally(""), ends_normally("")])
    progress = FakeProgress()
    agent = build_code_agent(
        model, FakeCodeSession([]), FakeSearch(), progress, "be brief", FakeSave()
    )

    state = ask(agent, "go")

    assert len(model.received) == 2
    assert refusals(progress) == [("refused", EMPTY_REPLY)]
    assert state["messages"][-1].content == ""


def test_an_empty_reply_after_code_was_run_is_refused():
    model = ScriptedModel([run_block("pass"), ends_normally(""), ends_normally("ok")])
    agent = build_code_agent(
        model,
        FakeCodeSession([NOTHING]),
        FakeSearch(),
        FakeProgress(),
        "be brief",
        FakeSave(),
    )

    state = ask(agent, "go")

    assert len(model.received) == 3
    assert state["messages"][-1].content == "ok"


def test_an_empty_reply_is_refused_again_after_a_block_ran_in_between():
    replies: list[str | AIMessage] = [
        ends_normally(""),
        run_block("pass"),
        ends_normally(""),
        ends_normally("ok"),
    ]
    model = ScriptedModel(replies)
    progress = FakeProgress()
    agent = build_code_agent(
        model,
        FakeCodeSession([NOTHING]),
        FakeSearch(),
        progress,
        "be brief",
        FakeSave(),
    )

    state = ask(agent, "go")

    assert len(model.received) == 4
    assert refusals(progress) == [("refused", EMPTY_REPLY)] * 2
    assert state["messages"][-1].content == "ok"


@pytest.mark.parametrize("max_steps", [1, 2])
def test_an_empty_reply_on_the_last_allowed_step_ends_the_turn(max_steps: int):
    replies: list[str | AIMessage] = [run_block("pass")] * (max_steps - 1)
    replies.append(ends_normally(""))
    model = ScriptedModel(replies)
    progress = FakeProgress()
    agent = build_code_agent(
        model,
        FakeCodeSession([NOTHING] * 3),
        FakeSearch(),
        progress,
        "be brief",
        FakeSave(),
        max_steps=max_steps,
    )

    state = ask(agent, "go")

    assert len(model.received) == max_steps
    assert refusals(progress) == []
    assert state["messages"][-1].content == ""


def test_an_empty_reply_that_was_cut_off_still_just_ends_the_turn():
    model = ScriptedModel([AIMessage("", response_metadata=finished_with("length"))])
    progress = FakeProgress()
    agent = build_code_agent(
        model, FakeCodeSession([]), FakeSearch(), progress, "be brief", FakeSave()
    )

    ask(agent, "go")

    assert len(model.received) == 1
    assert progress.events == []


def test_a_reply_that_starts_with_an_invented_result_is_refused_as_empty():
    invented = ends_normally(f"{INVENTED_START}\n```python run\nprint(1)\n```")
    model = ScriptedModel([invented, ends_normally("Done.")])
    session = FakeCodeSession([])
    progress = FakeProgress()
    agent = build_code_agent(
        model, session, FakeSearch(), progress, "be brief", FakeSave()
    )

    state = ask(agent, "go")

    assert session.runs == []
    assert refusals(progress) == [("refused", EMPTY_REPLY)]
    assert state["messages"][-1].content == "Done."


def test_text_before_an_invented_result_is_not_an_empty_reply():
    reply = ends_normally(f"The answer is 4.\n{INVENTED_START}")
    model = ScriptedModel([reply])
    progress = FakeProgress()
    agent = build_code_agent(
        model, FakeCodeSession([]), FakeSearch(), progress, "be brief", FakeSave()
    )

    ask(agent, "go")

    assert len(model.received) == 1
    assert progress.events == []


# --- the two notes never follow each other ---


def test_an_example_after_an_empty_reply_ends_the_turn():
    example = ends_normally("Run this yourself:\n```bash\nrm -rf build\n```")
    model = ScriptedModel([ends_normally(""), example])
    session = FakeCodeSession([])
    progress = FakeProgress()
    agent = build_code_agent(
        model, session, FakeSearch(), progress, "be brief", FakeSave()
    )

    state = ask(agent, "go")

    assert len(model.received) == 2
    assert session.runs == []
    assert refusals(progress) == [("refused", EMPTY_REPLY)]
    assert state["messages"][-1].content == example.content


def test_alternating_empty_and_unmarked_replies_do_not_use_every_step():
    replies: list[str | AIMessage] = [ends_normally(""), unmarked()] * 4
    model = ScriptedModel(replies)
    agent = build_code_agent(
        model, FakeCodeSession([]), FakeSearch(), FakeProgress(), "be brief", FakeSave()
    )

    ask(agent, "go")

    assert len(model.received) == 2


def test_an_empty_reply_straight_after_the_unmarked_note_ends_the_turn():
    model = ScriptedModel([run_block("pass"), unmarked(), ends_normally("")])
    progress = FakeProgress()
    agent = build_code_agent(
        model,
        FakeCodeSession([NOTHING]),
        FakeSearch(),
        progress,
        "be brief",
        FakeSave(),
    )

    ask(agent, "go")

    assert len(model.received) == 3
    assert refusals(progress) == [("refused", NOT_MARKED)]


# --- long results are saved ---


def test_a_long_part_of_a_result_is_saved_whole_and_the_model_is_told_the_file():
    stdout = "".join(f"row {number}\n" for number in range(2_000))
    model = ScriptedModel([run_block("print(rows)"), ends_normally("ok")])
    session = FakeCodeSession([CodeResult(stdout, "warning\n", None, None)])
    save = FakeSave()
    agent = build_code_agent(
        model, session, FakeSearch(), FakeProgress(), "be brief", save
    )

    state = ask(agent, "go")

    assert save.texts == [stdout]
    [seen] = observations(state)
    assert "the full text is in saved/1.txt" in seen
    assert "<stderr>warning\n</stderr>" in seen


def test_a_long_answer_is_saved_whole_and_the_stored_answer_names_the_file():
    long_answer = "H" + "a" * 30_000 + "T"
    model = ScriptedModel([run_block("FINAL(...)")])
    session = FakeCodeSession([answers(long_answer)])
    progress = FakeProgress()
    save = FakeSave()
    agent = build_code_agent(model, session, FakeSearch(), progress, "be brief", save)

    state = ask(agent, "go")

    assert save.texts == [long_answer]
    assert ("answered", long_answer) in progress.events
    assert "the full text is in saved/1.txt" in state["messages"][-1].content


def test_when_saving_fails_a_long_answer_is_cut_as_before():
    long_answer = "H" + "a" * 30_000 + "T"
    model = ScriptedModel([run_block("FINAL(...)")])
    session = FakeCodeSession([answers(long_answer)])
    save = FakeSave(OSError("disk full"))
    agent = build_code_agent(
        model, session, FakeSearch(), FakeProgress(), "be brief", save
    )

    state = ask(agent, "go")

    stored = state["messages"][-1].content
    assert stored.startswith("Haaa")
    assert stored.endswith("aaT")
    assert "10,002 characters cut]" in stored
    assert "the full text is in" not in stored


def test_the_react_file_tool_can_read_what_the_code_loop_saved(tmp_path: Path):
    workspace = Workspace(tmp_path)
    stdout = "".join(f"row {number}\n" for number in range(1, 5_001))
    model = ScriptedModel([run_block("print(rows)"), ends_normally("ok")])
    session = FakeCodeSession([CodeResult(stdout, "", None, None)])
    agent = build_code_agent(
        model,
        session,
        FakeSearch(),
        FakeProgress(),
        "be brief",
        OutputStore(workspace).save,
    )
    read_file = {tool.name: tool for tool in filesystem_tools(workspace)}["read_file"]

    state = ask(agent, "go")

    [seen] = observations(state)
    path = ".mini-harness/outputs/1.txt"
    assert f"the full text is in {path}" in seen
    assert read_file.invoke({"path": path, "start_line": 2_500, "max_lines": 1}) == (
        "row 2500\n[lines 2,500 to 2,500 of 5,000; go on with start_line=2501]"
    )
