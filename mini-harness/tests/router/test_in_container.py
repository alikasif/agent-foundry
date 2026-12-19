"""Python variables across turns of both loops, in a real container."""

from pathlib import Path

import pytest

from mini_harness.agent.graph import build_agent
from mini_harness.codeact.graph import build_code_agent
from mini_harness.router.conversation import Conversation
from mini_harness.sandbox.docker.session import docker_code_session
from mini_harness.terminal.chat import Workbench, run_turn
from mini_harness.terminal.render import CodePrinter
from tests.fakes import FakeSave, FakeSearch, ScriptedModel, ends_normally, unchecked

IMAGE = "python:3.13-slim"


@pytest.fixture
def work(tmp_path: Path) -> Workbench:
    """A workbench on an empty folder for a turn that changes no file."""
    return unchecked(tmp_path)


def run_block(code: str):
    return ends_normally(f"Running.\n```python run\n{code}\n```")


@pytest.mark.docker
def test_variables_survive_a_react_turn_between_two_codeact_turns(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], work: Workbench
):
    code_model = ScriptedModel(
        [
            run_block("x = 41"),
            ends_normally("Stored."),
            run_block("FINAL(x + 1)"),
        ]
    )
    react = build_agent(ScriptedModel(["Hello."]), [], "react prompt", FakeSave())
    with docker_code_session(tmp_path, IMAGE, network=False) as session:
        codeact = build_code_agent(
            code_model, session, FakeSearch(), CodePrinter(), "code prompt", FakeSave()
        )
        router = ScriptedModel(["code", "tools", "code"])
        conversation = Conversation({"react": react, "codeact": codeact}, router)

        run_turn(conversation, "remember 41", work)
        run_turn(conversation, "say hello", work)
        run_turn(conversation, "add one to it", work)

    out = capsys.readouterr().out
    assert [line for line in out.splitlines() if line.startswith("[mode]")] == [
        "[mode] codeact",
        "[mode] react",
        "[mode] codeact",
    ]
    assert out.endswith("[run] python, 1 line\n42\n")
