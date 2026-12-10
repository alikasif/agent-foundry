from harness.goal.model import CheckResult
from harness.goal.ports import Worker

_TIMEOUT_S = 600
_SHOWN = 4000  # characters from the end of the output, where the failures are


class CommandCheck:
    """Passes when the command exits with 0."""

    def __init__(self, command: str) -> None:
        self.description = command

    async def run(self, worker: Worker) -> CheckResult:
        result = await worker.run(self.description, _TIMEOUT_S)
        output = "\n".join(filter(None, [result.output, result.error]))
        return CheckResult(
            passed=result.exit_code == 0 and not result.timed_out,
            output=output[-_SHOWN:],
            exit_code=result.exit_code,
        )
