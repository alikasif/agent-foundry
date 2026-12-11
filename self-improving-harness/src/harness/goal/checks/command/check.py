from harness.goal.model import CHECK_TIMEOUT_S, CheckResult
from harness.goal.ports import Worker

_SHOWN = 4000  # characters from the end of the output, where the failures are


class CommandCheck:
    """Passes when the command exits with 0."""

    def __init__(self, command: str) -> None:
        self.description = command

    async def run(self, worker: Worker) -> CheckResult:
        result = await worker.run(self.description, CHECK_TIMEOUT_S)
        output = "\n".join(filter(None, [result.output, result.error]))
        return CheckResult(
            passed=result.exit_code == 0 and not result.timed_out,
            output=output[-_SHOWN:],
            exit_code=result.exit_code,
            timed_out=result.timed_out,
        )
