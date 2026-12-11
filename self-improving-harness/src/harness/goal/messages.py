"""What the runner tells the working agent."""

from harness.goal.model import CHECK_TIMEOUT_S, CheckResult, Proposal, Resume


def first_message(goal: str, proposal: Proposal) -> str:
    steps = "\n".join(f"{n}. {step}" for n, step in enumerate(proposal.steps, 1))
    return f"""Goal: {goal}

Plan:
{steps}

Findings from planning:
{proposal.findings}

The goal is done when this command exits with 0: {proposal.check}

You cannot change the goal or the check; if one of them is wrong, call ask_user."""


def failed_message(check: str, result: CheckResult) -> str:
    if result.timed_out:
        how = f"timed out after {CHECK_TIMEOUT_S} s"
    else:
        how = f"failed with exit code {result.exit_code}"
    return f"""The check `{check}` {how}.

{result.output}

Fix the cause and go on."""


def resumed_message(check: str, answer: Resume) -> str:
    comment = f"The user says: {answer.comment}\n" if answer.comment else ""
    return f"{comment}Go on with the goal. The check is: {check}"
