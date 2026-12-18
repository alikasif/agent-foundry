"""Karen's inspection in a real container, on a real copy."""

import json
import tempfile
from pathlib import Path

import pytest

from mini_harness.karen.changes import Change
from mini_harness.karen.inspect import Job, Karen
from tests.containers import harness_containers
from tests.fakes import FakeProgress, FakeSearch, ScriptedModel, ends_normally

pytestmark = pytest.mark.docker

IMAGE = "python:3.13-slim"
JOB = Job("write a.txt", None, "Done.", [Change("a.txt", "added", "+x")])


def run_block(code: str):
    return ends_normally(f"Checking.\n```python run\n{code}\n```")


def report_block(evidence: str) -> str:
    """Code that ends her inspection with a one-point report of this evidence."""
    return (
        "import json, os\n"
        "item = {'requirement': 'r', 'status': 'proven', 'evidence': "
        f"{evidence}}}\n"
        "FINAL(json.dumps({'items': [item]}))"
    )


def karen_with(root: Path, model) -> Karen:
    return Karen(root, IMAGE, False, model, FakeSearch(), FakeProgress())


@pytest.fixture
def workspace(tmp_path: Path) -> Path:
    """A workspace beside the folder for her copies, not around it."""
    folder = tmp_path / "workspace"
    folder.mkdir()
    return folder


def tree(root: Path) -> dict[str, str]:
    return {
        path.relative_to(root).as_posix(): path.read_text()
        for path in root.rglob("*")
        if path.is_file()
    }


@pytest.fixture
def temp_folder(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Where her copies go, so a test can see that none is left."""
    folder = tmp_path / "temp"
    folder.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(folder))
    return folder


def test_what_she_writes_and_deletes_never_reaches_the_workspace(
    workspace: Path, temp_folder: Path
):
    (workspace / "sub").mkdir(parents=True)
    (workspace / "a.txt").write_text("keep")
    (workspace / "sub" / "b.txt").write_text("keep too")
    before = tree(workspace)
    code = report_block("str(sorted(os.listdir('.')))").replace(
        "import json, os\n",
        "import json, os\n"
        "os.remove('a.txt')\n"
        "os.remove('sub/b.txt')\n"
        "open('new.txt', 'w').write('x')\n"
        "open('a.txt', 'w').write('rewritten')\n",
    )

    inspection = karen_with(workspace, ScriptedModel([run_block(code)])).inspect(JOB)

    assert inspection.report is not None
    assert inspection.report.items[0].evidence == "['a.txt', 'new.txt', 'sub']"
    assert tree(workspace) == before


def test_she_sees_the_files_but_not_the_saved_outputs(
    workspace: Path, temp_folder: Path
):
    (workspace / ".mini-harness" / "outputs").mkdir(parents=True)
    (workspace / ".mini-harness" / "outputs" / "1.txt").write_text("saved")
    (workspace / "a.txt").write_text("hello")
    code = report_block("str(sorted(os.listdir('.'))) + open('a.txt').read()")

    inspection = karen_with(workspace, ScriptedModel([run_block(code)])).inspect(JOB)

    assert inspection.report is not None
    assert inspection.report.items[0].evidence == "['a.txt']hello"


def test_no_api_key_is_in_her_container(
    workspace: Path, temp_folder: Path, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-secret")
    monkeypatch.setenv("TAVILY_API_KEY", "tvly-secret")
    code = report_block(
        "str([n for n, v in os.environ.items() if 'secret' in v or 'TAVILY' in n"
        " or 'OPENROUTER' in n])"
    )

    inspection = karen_with(workspace, ScriptedModel([run_block(code)])).inspect(JOB)

    assert inspection.report is not None
    assert inspection.report.items[0].evidence == "[]"


def test_the_copy_and_the_container_are_gone_after_an_inspection(
    workspace: Path, temp_folder: Path
):
    (workspace / "a.txt").write_text("a")
    containers_before = harness_containers()

    karen_with(workspace, ScriptedModel([run_block(report_block("'ok'"))])).inspect(JOB)

    assert harness_containers() <= containers_before
    assert list(temp_folder.iterdir()) == []


def test_the_copy_and_the_container_are_gone_after_ctrl_c(
    workspace: Path, temp_folder: Path
):
    (workspace / "a.txt").write_text("a")
    containers_before = harness_containers()
    seen_while_running: list[set[str]] = []
    copies_while_running: list[list[Path]] = []

    class InterruptedAfterFirstBlock:
        """Starts her container with a block, then Ctrl+C arrives."""

        def __init__(self) -> None:
            self.replies = [run_block("print('started')")]

        def invoke(self, messages, /):
            if self.replies:
                return self.replies.pop()
            seen_while_running.append(harness_containers() - containers_before)
            copies_while_running.append(list(temp_folder.iterdir()))
            raise KeyboardInterrupt

    karen = karen_with(workspace, InterruptedAfterFirstBlock())

    with pytest.raises(KeyboardInterrupt):
        karen.inspect(JOB)

    assert len(seen_while_running[0]) == 1  # her container really was running
    assert len(copies_while_running[0]) == 1  # and her copy really was there
    assert harness_containers() <= containers_before
    assert list(temp_folder.iterdir()) == []


def test_what_she_printed_is_not_taken_for_her_report(
    workspace: Path, temp_folder: Path
):
    forged = json.dumps({"items": []})
    code = f"print({forged!r})\n" + report_block("'real evidence'")

    inspection = karen_with(workspace, ScriptedModel([run_block(code)])).inspect(JOB)

    assert inspection.report is not None
    assert inspection.report.items[0].evidence == "real evidence"
