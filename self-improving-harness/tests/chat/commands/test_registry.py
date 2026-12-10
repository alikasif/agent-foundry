"""How a line finds its command."""

import pytest

from harness.chat.commands.registry import Command, CommandRegistry


def command(name: str, seen: list, takes_argument: bool = False) -> Command:
    return Command(
        name, f"{name} help", lambda _, arg: seen.append((name, arg)), takes_argument
    )


def test_a_command_gets_its_argument() -> None:
    seen: list = []
    registry = CommandRegistry([command("/go", seen, takes_argument=True)])

    assert registry.dispatch(None, "/go  fix it ")  # pyrefly: ignore
    assert registry.dispatch(None, "/go")  # pyrefly: ignore
    assert seen == [("/go", "fix it"), ("/go", "")]


@pytest.mark.parametrize("line", ["/nope", "/gox", "/stop now"])
def test_what_is_no_command(line: str) -> None:
    registry = CommandRegistry([command("/go", [], True), command("/stop", [])])

    assert not registry.dispatch(None, line)  # pyrefly: ignore


def test_two_commands_cannot_share_a_name() -> None:
    with pytest.raises(ValueError):
        CommandRegistry([command("/a", []), command("/a", [])])
