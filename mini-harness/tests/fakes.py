import subprocess
import time
from collections.abc import Iterator, Sequence
from pathlib import Path
from typing import Any

from langchain_core.callbacks import CallbackManagerForLLMRun
from langchain_core.language_models import GenericFakeChatModel
from langchain_core.messages import AIMessage, AIMessageChunk, BaseMessage
from langchain_core.outputs import ChatGenerationChunk

from mini_harness.karen.changes import Change
from mini_harness.karen.inspect import Inspection, Job
from mini_harness.sandbox.base import CodeResult, CommandResult, Search, SearchReply
from mini_harness.terminal.chat import Workbench


class ScriptedModel:
    """A model that returns the given replies in order and records what it was sent.

    A reply is text, or a ready-made message when the test needs tool calls.
    """

    def __init__(self, replies: list[str | AIMessage]) -> None:
        self._replies = list(replies)
        self.received: list[list[BaseMessage]] = []

    def invoke(self, messages: list[BaseMessage], /) -> AIMessage:
        self.received.append(list(messages))
        reply = self._replies.pop(0)
        return AIMessage(reply) if isinstance(reply, str) else reply


class FakeSandbox:
    """A sandbox that returns the given result and records the commands it was sent."""

    def __init__(self, result: CommandResult) -> None:
        self.result = result
        self.commands: list[tuple[str, int]] = []

    def run(self, command: str, timeout: int) -> CommandResult:
        self.commands.append((command, timeout))
        return self.result


class FakeCodeSession:
    """A code session that returns the given results in order.

    Records the (language, code) and the time limit of each run. Before it returns
    a result, it makes the given (query, max_results) searches, as code would, and
    records the replies.
    """

    def __init__(
        self,
        results: list[CodeResult],
        searches: Sequence[tuple[str, int]] = (),
    ) -> None:
        self._results = list(results)
        self._searches = list(searches)
        self.runs: list[tuple[str, str]] = []
        self.timeouts: list[int] = []
        self.replies: list[SearchReply] = []

    def run(self, language: str, code: str, timeout: int, search: Search) -> CodeResult:
        self.runs.append((language, code))
        self.timeouts.append(timeout)
        self.replies.extend(search(query, count) for query, count in self._searches)
        return self._results.pop(0)


class FakeSave:
    """A save function that keeps the texts it was given, and names each one.

    With an error, it saves nothing and raises that instead.
    """

    def __init__(self, error: OSError | None = None) -> None:
        self.texts: list[str] = []
        self.error = error

    def __call__(self, text: str) -> str:
        if self.error is not None:
            raise self.error
        self.texts.append(text)
        return f"saved/{len(self.texts)}.txt"


class FakeProgress:
    """A code progress that records what it was told, as (event, details...)."""

    def __init__(self) -> None:
        self.events: list[tuple[Any, ...]] = []

    def started(self, language: str, code: str) -> None:
        self.events.append(("started", language, code))

    def finished(self, result: CodeResult) -> None:
        self.events.append(("finished", result))

    def refused(self, reason: str) -> None:
        self.events.append(("refused", reason))

    def searched(self, query: str) -> None:
        self.events.append(("searched", query))

    def answered(self, text: str) -> None:
        self.events.append(("answered", text))


class FakeSearch:
    """A search client that returns the given response, or raises the given error.

    Records the (query, max_results) of each search.
    """

    def __init__(
        self, response: dict[str, Any] | None = None, error: Exception | None = None
    ) -> None:
        self.response = response if response is not None else {"results": []}
        self.error = error
        self.searches: list[tuple[str, int]] = []

    def search(self, query: str, *, max_results: int) -> dict[str, Any]:
        self.searches.append((query, max_results))
        if self.error is not None:
            raise self.error
        return self.response


class StreamingModel(GenericFakeChatModel):
    """A chat model that streams its reply word by word, pausing before each word.

    Build it with `streaming=True`: the model only streams inside `invoke` when
    that is passed explicitly, as it is for the real OpenRouter model.
    """

    streaming: bool = True
    delay_seconds: float = 0.0

    def _stream(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: CallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> Iterator[ChatGenerationChunk]:
        for chunk in super()._stream(messages, stop, run_manager, **kwargs):
            time.sleep(self.delay_seconds)
            yield chunk


class ReasoningModel(StreamingModel):
    """A streaming model that thinks aloud before it answers, as some real ones do.

    It streams `reasoning` in the chunks' `reasoning_content`, then `answer`, for
    every reply. Build it with `streaming=True`, as for StreamingModel.
    """

    reasoning: str = ""
    answer: str = ""

    def _stream(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: CallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> Iterator[ChatGenerationChunk]:
        thinking = AIMessageChunk(
            content="", additional_kwargs={"reasoning_content": self.reasoning}
        )
        for message in (thinking, AIMessageChunk(content=self.answer)):
            chunk = ChatGenerationChunk(message=message)
            if run_manager:
                run_manager.on_llm_new_token(chunk.text, chunk=chunk)
            yield chunk


def finished_with(reason: str) -> dict[str, Any]:
    """The response metadata of a reply that the provider ended for this reason."""
    return {"finish_reason": reason}


def ends_normally(text: str) -> AIMessage:
    """A model reply with this text that the provider ended in the normal way."""
    return AIMessage(text, response_metadata=finished_with("stop"))


def call_tools(*calls: tuple[str, dict[str, Any]]) -> AIMessage:
    """A model reply that asks for the given (tool name, arguments) calls."""
    return AIMessage(
        "",
        tool_calls=[
            {"type": "tool_call", "name": name, "args": args, "id": f"call-{index}"}
            for index, (name, args) in enumerate(calls, start=1)
        ],
        response_metadata=finished_with("tool_calls"),
    )


class ScriptedInspector:
    """An inspector that returns the given inspections in order, and records its jobs."""

    def __init__(self, inspections: list[Inspection]) -> None:
        self._inspections = list(inspections)
        self.jobs: list[Job] = []

    def inspect(self, job: Job) -> Inspection:
        self.jobs.append(job)
        return self._inspections.pop(0)


class NoInspector:
    """An inspector for a turn in which no file changes: it must not be called."""

    def inspect(self, job: Job) -> Inspection:
        raise AssertionError(f"she should not have been called: {job}")


class FakeVerdicts:
    """Verdicts that record what they were told, as (event, details...)."""

    def __init__(self) -> None:
        self.events: list[tuple[Any, ...]] = []

    def checking(self, changes: list[Change]) -> None:
        self.events.append(("checking", changes))

    def judged(self, inspection: Inspection) -> None:
        self.events.append(("judged", inspection))

    def sent_back(self) -> None:
        self.events.append(("sent_back",))

    def not_checked(self, reason: str) -> None:
        self.events.append(("not_checked", reason))


def unchecked(root: Path) -> Workbench:
    """A workbench for a turn that changes no file: its inspector fails if called."""
    return Workbench(root, NoInspector(), FakeVerdicts())


def harness_containers() -> set[str]:
    """The ids of the mini-harness containers that exist now, running or not."""
    listed = subprocess.run(
        ["docker", "ps", "-a", "--quiet", "--filter", "label=mini-harness"],
        capture_output=True,
        text=True,
        check=True,
    )
    return set(listed.stdout.split())
