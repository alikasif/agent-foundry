"""The check a goal uses. A new check is a folder here and a change to this file."""

from harness.goal.checks.command.check import CommandCheck
from harness.goal.ports import Check


def build_check(command: str) -> Check:
    return CommandCheck(command)
