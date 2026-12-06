"""Each model response with token counts becomes one ``usage`` step."""

import asyncio

from google.adk.events.event import Event
from google.adk.models.llm_response import LlmResponse
from google.genai import types

from harness.agent.session import Step, _steps
from tests.agent.test_session import kinds, make, steps
from tests.fakes import planned, reply, text


def counted(
    response: LlmResponse, prompt: int, output: int, cached: int | None = None
) -> LlmResponse:
    response.usage_metadata = types.GenerateContentResponseUsageMetadata(
        prompt_token_count=prompt,
        candidates_token_count=output,
        cached_content_token_count=cached,
    )
    return response


def test_every_response_with_counts_gives_one_usage_step() -> None:
    session, _, _ = make(
        counted(reply(planned()), 100, 20),
        counted(reply(text("done")), 150, 5, cached=100),
    )

    found = asyncio.run(steps(session, "go"))

    usage = [step for step in found if step.kind == "usage"]
    assert [step.data for step in usage] == [
        {"prompt": 100, "output": 20, "cached": 0},
        {"prompt": 150, "output": 5, "cached": 100},
    ]
    assert kinds(found).count("usage") == 2


def test_a_response_without_counts_gives_no_usage_step() -> None:
    session, _, _ = make(reply(text("hi")))

    found = asyncio.run(steps(session, "go"))

    assert found == [Step("text", "", {"text": "hi"})]


def test_a_partial_event_carries_no_usage() -> None:
    event = Event(
        author="a",
        partial=True,
        usage_metadata=types.GenerateContentResponseUsageMetadata(
            prompt_token_count=9, candidates_token_count=9
        ),
    )

    assert list(_steps(event)) == []


def test_missing_numbers_count_as_zero() -> None:
    event = Event(
        author="a",
        usage_metadata=types.GenerateContentResponseUsageMetadata(),
    )

    assert list(_steps(event)) == [
        Step("usage", "", {"prompt": 0, "output": 0, "cached": 0})
    ]
