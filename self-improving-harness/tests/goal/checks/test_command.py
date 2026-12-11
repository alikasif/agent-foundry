import asyncio

import pytest

from harness.goal.checks.registry import build_check
from harness.goal.model import Proposal, Round
from harness.sandbox.container import ExecResult


class Runs:
    """A Worker whose every command ends the same way."""

    def __init__(self, result: ExecResult) -> None:
        self.result = result
        self.asked: list[tuple[str, float]] = []

    def adopt(self, proposal: Proposal) -> None:
        raise NotImplementedError

    async def work(self, message: str) -> Round:
        raise NotImplementedError

    async def run(self, command: str, timeout_s: float) -> ExecResult:
        self.asked.append((command, timeout_s))
        return self.result


TIMED_OUT = ExecResult("", error="Timed out after 600 s.", timed_out=True)


@pytest.mark.parametrize(
    ("result", "passed"),
    [
        (ExecResult("3 passed", exit_code=0), True),
        (ExecResult("1 failed", exit_code=1), False),
        (ExecResult("bash: nope: command not found", exit_code=127), False),
        (TIMED_OUT, False),
        (ExecResult("", exit_code=0, timed_out=True), False),
    ],
)
def test_only_exit_code_zero_passes(result: ExecResult, passed: bool) -> None:
    worker = Runs(result)

    found = asyncio.run(build_check("pytest -q").run(worker))

    assert found.passed is passed
    assert worker.asked == [("pytest -q", 600)]


def test_the_agent_gets_the_end_of_a_long_output() -> None:
    worker = Runs(ExecResult("a" * 9000 + "END", exit_code=1))

    found = asyncio.run(build_check("x").run(worker))

    assert len(found.output) == 4000 and found.output.endswith("END")


def test_a_timeout_says_why() -> None:
    found = asyncio.run(build_check("x").run(Runs(TIMED_OUT)))

    assert found.timed_out and "Timed out" in found.output
