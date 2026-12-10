"""The look before a goal: a real sandbox that cannot change the copy."""

import asyncio
from pathlib import Path

import pytest

from harness.agent.planning import open_look
from harness.agent.session import Step
from harness.tools.propose.tool import Proposed
from harness.workspace.snapshot import create_copy, remove_copy
from tests.fakes import ScriptedLlm, call, reply, text

IMAGE = Path(__file__).parents[2] / "image"


@pytest.mark.docker
def test_the_look_reads_the_copy_and_cannot_change_it(
    image: str, tmp_path: Path
) -> None:
    source = tmp_path / "project"
    source.mkdir()
    (source / "a.txt").write_text("hello\n")
    copy = create_copy(source, tmp_path / "sessions")
    command = "touch /workspace/new; cat /workspace/a.txt"
    proposal = call("propose", "c2", understanding="u", steps=["s"], check="true")
    llm = ScriptedLlm(
        script=[
            reply(call("bash", "c1", command=command)),
            reply(proposal),
            reply(text("done")),
        ]
    )

    async def look() -> tuple[list[Step], Proposed | None]:
        async with open_look(llm, copy, network=False, image_dir=IMAGE) as opened:
            steps = [step async for step in opened.session.send("plan it")]
            return steps, opened.proposals.take()

    steps, proposed = asyncio.run(look())

    ran = next(s.data for s in steps if s.kind == "tool_result" and s.name == "bash")
    assert "hello" in ran["output"]
    assert "Read-only" in ran["output"]
    assert not (copy.work / "new").exists()
    assert proposed == Proposed("u", ("s",), "true", "")
    assert copy.root.exists()  # unchanged, yet not removed: the chat works on it
    remove_copy(copy)
