"""Saved outputs seen from inside the container, as the other mode would read them."""

from pathlib import Path

import pytest

from mini_harness.codeact.observation import observation
from mini_harness.sandbox.base import SearchReply
from mini_harness.sandbox.docker.container import docker_sandbox
from mini_harness.sandbox.docker.session import docker_code_session
from mini_harness.tools.filesystem.tools import filesystem_tools
from mini_harness.workspace.outputs import OutputStore
from mini_harness.workspace.paths import Workspace

IMAGE = "python:3.13-slim"
TIMEOUT = 60
TEXT = "first \u00e9\n" + "".join(f"line {number}\n" for number in range(2, 3_001))


def no_search(query: str, max_results: int) -> SearchReply:
    raise AssertionError(f"unexpected search: {query!r}")


@pytest.mark.docker
def test_bash_reads_a_saved_output_by_the_path_in_the_note(tmp_path: Path):
    path = OutputStore(Workspace(tmp_path)).save(TEXT)

    with docker_sandbox(tmp_path, IMAGE, network=False) as sandbox:
        whole = sandbox.run(f"cat {path}", TIMEOUT)
        middle = sandbox.run(f"sed -n 1500p {path}", TIMEOUT)

    assert whole.output == TEXT
    assert middle.output == "line 1500\n"


@pytest.mark.docker
def test_code_reads_a_saved_output_by_the_path_in_the_note(tmp_path: Path):
    path = OutputStore(Workspace(tmp_path)).save(TEXT)
    code = f"print(open({path!r}, encoding='utf-8').read(), end='')"

    with docker_code_session(tmp_path, IMAGE, network=False) as session:
        result = session.run("python", code, TIMEOUT, no_search)

    assert result.stdout == TEXT


@pytest.mark.docker
def test_an_outputs_folder_the_code_turned_into_a_link_is_not_followed(
    tmp_path: Path,
):
    workspace = Workspace(tmp_path)
    store = OutputStore(workspace)
    store.save("first")
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "keep.txt").write_text("keep me")
    relink = "rm -rf .mini-harness/outputs && ln -s ../docs .mini-harness/outputs"

    with docker_sandbox(tmp_path, IMAGE, network=False) as sandbox:
        sandbox.run(relink, TIMEOUT)

    with pytest.raises(OSError):
        store.save("second")
    assert sorted(path.name for path in (tmp_path / "docs").iterdir()) == ["keep.txt"]


@pytest.mark.docker
def test_what_a_code_block_printed_is_saved_whole_and_both_other_readers_get_it(
    tmp_path: Path,
):
    workspace = Workspace(tmp_path)
    code = "for number in range(1, 5001): print('row', number)"

    with docker_code_session(tmp_path, IMAGE, network=False) as session:
        result = session.run("python", code, TIMEOUT, no_search)
    message = observation([result], OutputStore(workspace).save)

    path = ".mini-harness/outputs/1.txt"
    assert f"the full text is in {path}" in message.text
    with docker_sandbox(tmp_path, IMAGE, network=False) as sandbox:
        assert sandbox.run(f"cat {path}", TIMEOUT).output == result.stdout
    read_file = {tool.name: tool for tool in filesystem_tools(workspace)}["read_file"]
    assert read_file.invoke({"path": path, "start_line": 5_000}) == "row 5000\n"
