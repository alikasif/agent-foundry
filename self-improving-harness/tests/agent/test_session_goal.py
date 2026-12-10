"""What a goal asks of the chat session: take a plan, run a check. No Docker."""

import asyncio

import pytest

from harness.agent import session as module
from harness.sandbox.container import ExecResult, SandboxError
from tests.agent import test_session
from tests.agent.test_session_pause import Recorded, make
from tests.fakes import call, reply, text


def test_the_adopted_plan_replaces_an_unfinished_one() -> None:
    old = call("plan", "p1", understanding="old goal", steps=["old"])
    # This ``make`` gives the agent the plan tool.
    chat, llm, _ = test_session.make(reply(old), reply(text("a")), reply(text("b")))

    async def run() -> None:
        await test_session.steps(chat, "one")
        chat.adopt_plan("new goal", ["new"])
        await test_session.steps(chat, "two")

    asyncio.run(run())

    shown = str(llm.requests[-1].config.system_instruction)
    assert "1. [ ] new" in shown
    assert "old" not in shown
    assert chat.plan_text == "new goal\n\n1. [ ] new"


def test_run_command_thaws_runs_and_freezes(monkeypatch: pytest.MonkeyPatch) -> None:
    container = Recorded()

    async def run_bash(target: object, command: str, *, timeout_s: float) -> ExecResult:
        assert (target, command, timeout_s) == (container, "pytest -q", 600)
        assert container.done == ["unpause"]
        return ExecResult("ok", exit_code=0)

    monkeypatch.setattr(module, "run_bash", run_bash)
    chat, _ = make(container)

    result = asyncio.run(chat.run_command("pytest -q", 600))

    assert result == ExecResult("ok", exit_code=0)
    assert container.done == ["unpause", "pause"]


def test_run_command_freezes_even_when_the_command_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def run_bash(target: object, command: str, *, timeout_s: float) -> ExecResult:
        raise SandboxError("no shell")

    monkeypatch.setattr(module, "run_bash", run_bash)
    container = Recorded()
    chat, _ = make(container)

    with pytest.raises(SandboxError, match="no shell"):
        asyncio.run(chat.run_command("pytest -q", 600))

    assert container.done == ["unpause", "pause"]
