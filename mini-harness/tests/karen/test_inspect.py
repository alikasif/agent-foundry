import json
import os
import sys
import tempfile
from collections.abc import Callable, Generator
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path

import pytest
from langchain_core.messages import AIMessage, UsageMetadata

from mini_harness.codeact.prompt import code_prompt
from mini_harness.karen import inspect as karen_inspect
from mini_harness.karen.changes import Change, NotCopied
from mini_harness.karen.inspect import (
    MAX_NAMED,
    MAX_STEPS,
    Inspection,
    Job,
    Karen,
    copy_workspace,
)
from mini_harness.karen.prompt import inspection_message, karen_prompt
from mini_harness.karen.report import Item, Report
from mini_harness.router.choose import Exchange
from mini_harness.sandbox.base import CodeResult, CodeSession
from tests.fakes import (
    FakeCodeSession,
    FakeProgress,
    FakeSearch,
    ScriptedModel,
    ends_normally,
)
from tests.junctions import make_folder_link

GOOD = {"items": [{"requirement": "r", "status": "proven", "evidence": "e"}]}
GOOD_REPORT = Report(items=[Item(requirement="r", status="proven", evidence="e")])
RUN_FINAL = ends_normally("Checking.\n```python run\nFINAL(json.dumps(report))\n```")


def reply(text: str, input_tokens: int = 0, output_tokens: int = 0) -> AIMessage:
    return AIMessage(
        text,
        response_metadata={"finish_reason": "stop"},
        usage_metadata=UsageMetadata(
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            total_tokens=input_tokens + output_tokens,
        ),
    )


def gives(report: dict | str) -> CodeResult:
    """What a session returns for a block that called FINAL with this report."""
    final = report if isinstance(report, str) else json.dumps(report)
    return CodeResult("printed noise", "", None, final)


@dataclass
class FakeDocker:
    """Stands in for docker_code_session. A session answers with the next results.

    It notes what the copy held when the session started.
    """

    sessions: list[list[CodeResult]]
    searches: list[tuple[str, int]] = field(default_factory=list)
    copies: list[Path] = field(default_factory=list)
    files_in_copy: list[list[str]] = field(default_factory=list)
    started_with: list[tuple[str, bool]] = field(default_factory=list)
    open_sessions: int = 0

    @contextmanager
    def code_session(
        self, workspace: Path, image: str, network: bool
    ) -> Generator[CodeSession]:
        self.copies.append(workspace)
        self.files_in_copy.append(
            sorted(
                p.relative_to(workspace).as_posix()
                for p in workspace.rglob("*")
                if p.is_file()
            )
        )
        self.started_with.append((image, network))
        self.open_sessions += 1
        try:
            yield FakeCodeSession(self.sessions.pop(0), self.searches)
        finally:
            self.open_sessions -= 1


def karen_with(
    root: Path,
    model: ScriptedModel,
    docker: FakeDocker,
    monkeypatch: pytest.MonkeyPatch,
    search: FakeSearch | None = None,
    progress: FakeProgress | None = None,
    network: bool = False,
) -> Karen:
    monkeypatch.setattr(karen_inspect, "docker_code_session", docker.code_session)
    return Karen(
        root,
        "the-image",
        network,
        model,
        search or FakeSearch(),
        progress or FakeProgress(),
    )


def job(earlier: Exchange | None = None) -> Job:
    return Job("write slug.py", earlier, "Done.", [Change("slug.py", "added", "+x")])


def test_her_report_is_read_from_what_FINAL_was_given_not_from_what_was_printed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    model = ScriptedModel([RUN_FINAL])
    docker = FakeDocker([[gives(GOOD)]])

    inspection = karen_with(tmp_path, model, docker, monkeypatch).inspect(job())

    assert inspection.report == GOOD_REPORT


def test_the_tokens_of_all_her_replies_are_added_up(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    model = ScriptedModel(
        [
            reply("Looking.\n```python run\nprint(1)\n```", 100, 10),
            reply(RUN_FINAL.text, 250, 30),
        ]
    )
    docker = FakeDocker([[CodeResult("1\n", "", None, None), gives(GOOD)]])

    inspection = karen_with(tmp_path, model, docker, monkeypatch).inspect(job())

    assert (inspection.input_tokens, inspection.output_tokens) == (350, 40)


def test_a_reply_that_reports_no_tokens_counts_as_none(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    model = ScriptedModel([RUN_FINAL])
    docker = FakeDocker([[gives(GOOD)]])

    inspection = karen_with(tmp_path, model, docker, monkeypatch).inspect(job())

    assert (inspection.input_tokens, inspection.output_tokens) == (0, 0)


def test_she_is_sent_her_instructions_and_one_message_with_the_job_and_nothing_else(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    model = ScriptedModel([RUN_FINAL])
    docker = FakeDocker([[gives(GOOD)]])
    earlier = Exchange("what is a slug?", "A URL name.")
    work = job(earlier)

    karen_with(tmp_path, model, docker, monkeypatch, network=True).inspect(work)

    system, only_message = model.received[0]
    assert system.text == karen_prompt(network=True)
    assert only_message.text == inspection_message(
        work.request, earlier, work.answer, work.changes
    )


def test_her_prompt_follows_the_network_setting(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    model = ScriptedModel([RUN_FINAL])
    docker = FakeDocker([[gives(GOOD)]])

    karen_with(tmp_path, model, docker, monkeypatch, network=False).inspect(job())

    assert model.received[0][0].text.startswith(code_prompt(False))
    assert docker.started_with == [("the-image", False)]


def test_a_missing_report_is_asked_for_once_more_from_scratch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    model = ScriptedModel(
        [reply("I think it is fine.", 10, 1), reply(RUN_FINAL.text, 20, 2)]
    )
    docker = FakeDocker([[], [gives(GOOD)]])

    inspection = karen_with(tmp_path, model, docker, monkeypatch).inspect(job())

    assert inspection == Inspection(GOOD_REPORT, 30, 3)
    assert len(docker.copies) == 2
    assert docker.copies[0] != docker.copies[1]
    first, second = model.received
    assert [m.text for m in first] == [m.text for m in second]


def test_a_malformed_report_is_asked_for_once_more(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    model = ScriptedModel([RUN_FINAL, RUN_FINAL])
    docker = FakeDocker([[gives("{not json")], [gives(GOOD)]])

    inspection = karen_with(tmp_path, model, docker, monkeypatch).inspect(job())

    assert inspection.report == GOOD_REPORT


def test_two_bad_reports_leave_no_report_and_no_third_try(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    model = ScriptedModel(
        [reply("fine", 5, 1), reply("still fine", 7, 2), reply("never asked")]
    )
    docker = FakeDocker([[], []])

    inspection = karen_with(tmp_path, model, docker, monkeypatch).inspect(job())

    assert inspection == Inspection(None, 12, 3)
    assert len(model.received) == 2


def test_running_out_of_steps_counts_as_no_report(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    looking = [
        ends_normally("Looking.\n```python run\nprint(1)\n```")
        for _ in range(MAX_STEPS)
    ]
    model = ScriptedModel([*looking, RUN_FINAL])
    quiet = CodeResult("1\n", "", None, None)
    docker = FakeDocker([[quiet] * MAX_STEPS, [gives(GOOD)]])

    inspection = karen_with(tmp_path, model, docker, monkeypatch).inspect(job())

    assert len(model.received) == MAX_STEPS + 1
    assert inspection.report == GOOD_REPORT


def test_she_works_on_a_copy_with_the_files_but_not_the_saved_outputs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    (tmp_path / "a.txt").write_text("a")
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "b.txt").write_text("b")
    (tmp_path / ".mini-harness" / "outputs").mkdir(parents=True)
    (tmp_path / ".mini-harness" / "outputs" / "1.txt").write_text("saved")
    docker = FakeDocker([[gives(GOOD)]])

    karen_with(tmp_path, ScriptedModel([RUN_FINAL]), docker, monkeypatch).inspect(job())

    assert docker.files_in_copy == [["a.txt", "sub/b.txt"]]
    assert docker.copies[0] != tmp_path


def test_the_copy_and_the_container_are_gone_when_the_inspection_ends(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    (tmp_path / "a.txt").write_text("a")
    docker = FakeDocker([[gives(GOOD)]])

    karen_with(tmp_path, ScriptedModel([RUN_FINAL]), docker, monkeypatch).inspect(job())

    assert docker.open_sessions == 0
    assert not docker.copies[0].exists()


def test_an_error_from_her_model_passes_on_and_leaves_no_copy_or_container(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    class Failing:
        def invoke(self, messages, /):
            raise ConnectionError("provider down")

    docker = FakeDocker([[]])
    monkeypatch.setattr(karen_inspect, "docker_code_session", docker.code_session)
    karen = Karen(tmp_path, "image", False, Failing(), FakeSearch(), FakeProgress())

    with pytest.raises(ConnectionError):
        karen.inspect(job())

    assert docker.open_sessions == 0
    assert not docker.copies[0].exists()


def test_ctrl_c_during_an_inspection_leaves_no_copy_or_container(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    class Interrupted:
        def invoke(self, messages, /):
            raise KeyboardInterrupt

    docker = FakeDocker([[]])
    monkeypatch.setattr(karen_inspect, "docker_code_session", docker.code_session)
    karen = Karen(tmp_path, "image", False, Interrupted(), FakeSearch(), FakeProgress())

    with pytest.raises(KeyboardInterrupt):
        karen.inspect(job())

    assert docker.open_sessions == 0
    assert not docker.copies[0].exists()


def test_every_search_she_makes_is_shown_and_goes_to_the_search_client(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    search = FakeSearch()
    progress = FakeProgress()
    docker = FakeDocker([[gives(GOOD)]], searches=[("slugify rules", 3)])

    karen_with(
        tmp_path, ScriptedModel([RUN_FINAL]), docker, monkeypatch, search, progress
    ).inspect(job())

    assert search.searches == [("slugify rules", 3)]
    assert ("searched", "slugify rules") in progress.events


def test_a_copy_has_the_files_and_changes_to_it_do_not_reach_the_original(
    tmp_path: Path,
):
    (tmp_path / "a.txt").write_text("original")
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "b.txt").write_text("b")

    with copy_workspace(tmp_path) as made:
        copy = made.folder
        assert (copy / "a.txt").read_text() == "original"
        assert (copy / "sub" / "b.txt").read_text() == "b"
        (copy / "a.txt").write_text("changed")
        (copy / "sub" / "b.txt").unlink()

    assert (tmp_path / "a.txt").read_text() == "original"
    assert (tmp_path / "sub" / "b.txt").exists()
    assert not copy.exists()
    assert made.not_copied == NotCopied()


def test_links_are_neither_followed_nor_copied(tmp_path: Path):
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "secret.txt").write_text("secret")
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    (workspace / "a.txt").write_text("a")
    make_folder_link(workspace / "link", outside)

    with copy_workspace(workspace) as made:
        names = sorted(path.name for path in made.folder.rglob("*"))

    assert names == ["a.txt"]


def test_a_file_link_is_not_copied(tmp_path: Path):
    outside = tmp_path / "secret.txt"
    outside.write_text("secret")
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    (workspace / "a.txt").write_text("a")
    try:
        (workspace / "link.txt").symlink_to(outside)
    except OSError:
        pytest.skip("this system does not allow file links")

    with copy_workspace(workspace) as made:
        assert sorted(path.name for path in made.folder.iterdir()) == ["a.txt"]


@contextmanager
def unreadable(path: Path) -> Generator[None]:
    """Make the file unreadable while the block runs, or skip if that cannot be done.

    On Windows another handle locks it. Elsewhere its permissions are removed, which
    does not stop root.
    """
    if sys.platform == "win32":
        import _winapi

        handle = _winapi.CreateFile(
            str(path), _winapi.GENERIC_READ, 0, 0, _winapi.OPEN_EXISTING, 0, 0
        )
        try:
            yield
        finally:
            _winapi.CloseHandle(handle)
        return
    # geteuid exists only off Windows, which the check above has already left.
    if os.geteuid() == 0:  # pyrefly: ignore[missing-attribute]
        pytest.skip("root can read any file")
    path.chmod(0)
    try:
        yield
    finally:
        path.chmod(0o600)


def test_a_file_that_cannot_be_read_is_left_out_and_the_rest_is_copied(
    tmp_path: Path,
):
    (tmp_path / "locked.txt").write_text("x")
    (tmp_path / "fine.txt").write_text("y")

    with unreadable(tmp_path / "locked.txt"), copy_workspace(tmp_path) as made:
        assert sorted(path.name for path in made.folder.iterdir()) == ["fine.txt"]
        assert made.not_copied == NotCopied(("locked.txt",))


def deny_listing(
    monkeypatch: pytest.MonkeyPatch, denied: Callable[[str], bool]
) -> None:
    """Make listing a folder whose name is `denied` fail, as an unreadable one does.

    On Linux, removing the temporary folder lists folders by file descriptor, so a
    descriptor goes to the real `scandir`.
    """
    real_scandir = os.scandir

    def scandir(path):
        if not isinstance(path, int) and denied(os.path.basename(path)):
            raise PermissionError("denied")
        return real_scandir(path)

    monkeypatch.setattr(os, "scandir", scandir)


def test_a_folder_that_cannot_be_listed_is_left_out_and_the_rest_is_copied(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    (tmp_path / "locked").mkdir()
    (tmp_path / "locked" / "inside.txt").write_text("x")
    (tmp_path / "open").mkdir()
    (tmp_path / "open" / "inside.txt").write_text("y")
    (tmp_path / "fine.txt").write_text("z")
    deny_listing(monkeypatch, lambda name: name == "locked")

    with copy_workspace(tmp_path) as made:
        copy = made.folder
        names = sorted(path.relative_to(copy).as_posix() for path in copy.rglob("*"))

    assert names == ["fine.txt", "open", "open/inside.txt"]
    assert made.not_copied == NotCopied(("locked",))


def test_a_long_list_of_files_that_could_not_be_copied_is_cut_and_says_how_many(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    for number in range(MAX_NAMED + 5):
        (tmp_path / f"locked{number:02}").mkdir()
    deny_listing(monkeypatch, lambda name: name.startswith("locked"))

    with copy_workspace(tmp_path) as made:
        pass

    names = [f"locked{number:02}" for number in range(MAX_NAMED)]
    assert made.not_copied == NotCopied(tuple(names), 5)


def test_a_workspace_that_holds_the_temp_folder_is_not_copied_into_itself(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    (tmp_path / "a.txt").write_text("a")
    (tmp_path / "tmp").mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path / "tmp"))

    with copy_workspace(tmp_path) as made:
        names = sorted(
            path.relative_to(made.folder).as_posix() for path in made.folder.rglob("*")
        )

    assert names == ["a.txt", "tmp"]
    assert made.not_copied == NotCopied()


def test_files_that_could_not_be_copied_are_named_to_her_and_shown_to_the_user(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    (tmp_path / "locked").mkdir()
    (tmp_path / "fine.txt").write_text("z")
    deny_listing(monkeypatch, lambda name: name == "locked")
    model = ScriptedModel([RUN_FINAL])
    docker = FakeDocker([[gives(GOOD)]])

    inspection = karen_with(tmp_path, model, docker, monkeypatch).inspect(job())

    assert inspection.not_copied == NotCopied(("locked",))
    assert inspection.report == GOOD_REPORT
    assert model.received[0][1].text == inspection_message(
        job().request, None, "Done.", job().changes, NotCopied(("locked",))
    )
    assert "could not be copied" in model.received[0][1].text


def test_a_clean_copy_leaves_nothing_to_report(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    docker = FakeDocker([[gives(GOOD)]])

    inspection = karen_with(
        tmp_path, ScriptedModel([RUN_FINAL]), docker, monkeypatch
    ).inspect(job())

    assert inspection.not_copied == NotCopied()
