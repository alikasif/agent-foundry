import _thread
import os
import subprocess
import sys
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path

import pytest
from langchain_core.messages import AIMessage

from mini_harness import cli
from mini_harness.codeact.observation import STOP_SEQUENCE
from mini_harness.sandbox.base import CodeResult, CodeSession, CommandResult, Sandbox
from mini_harness.sandbox.docker.container import SandboxStartError
from tests.fakes import (
    FakeCodeSession,
    FakeSandbox,
    FakeSearch,
    ReasoningModel,
    ScriptedModel,
    StreamingModel,
    call_tools,
    ends_normally,
)
from tests.junctions import make_junction


@dataclass
class FakeDocker:
    """Stands in for docker_sandbox, so these tests never start a container."""

    result: CommandResult = field(default_factory=lambda: CommandResult(0, "", False))
    starts: list[tuple[Path, str, bool]] = field(default_factory=list)
    running: bool = False

    @contextmanager
    def sandbox(self, workspace: Path, image: str, network: bool) -> Iterator[Sandbox]:
        self.starts.append((workspace, image, network))
        self.running = True
        try:
            yield FakeSandbox(self.result)
        finally:
            self.running = False


@dataclass
class FakeCodeDocker:
    """Stands in for docker_code_session, so these tests never start a container."""

    results: list[CodeResult] = field(default_factory=list)
    searches: list[tuple[str, int]] = field(default_factory=list)
    starts: list[tuple[Path, str, bool]] = field(default_factory=list)
    session: FakeCodeSession | None = None
    running: bool = False

    @contextmanager
    def code_session(
        self, workspace: Path, image: str, network: bool
    ) -> Iterator[CodeSession]:
        self.starts.append((workspace, image, network))
        self.session = FakeCodeSession(self.results, self.searches)
        self.running = True
        try:
            yield self.session
        finally:
            self.running = False


@pytest.fixture(autouse=True)
def fake_code_docker(monkeypatch: pytest.MonkeyPatch) -> FakeCodeDocker:
    docker = FakeCodeDocker()
    monkeypatch.setattr(cli, "docker_code_session", docker.code_session)
    return docker


@pytest.fixture(autouse=True)
def fake_docker(monkeypatch: pytest.MonkeyPatch) -> FakeDocker:
    docker = FakeDocker()
    monkeypatch.setattr(cli, "docker_sandbox", docker.sandbox)
    return docker


@pytest.fixture(autouse=True)
def tavily_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TAVILY_API_KEY", "test-tavily-key")


@pytest.fixture(autouse=True)
def openrouter_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")


@pytest.fixture(autouse=True)
def models_asked_for(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """The model ids cli.main asked for, with a model that just says hello.

    Every test gets this, so none can build the real OpenRouter client, even when
    the code under test is broken. A test that needs another model replaces it.
    """
    asked_for: list[str] = []

    def fake_model(model_id: str, tools=(), stop=()):
        asked_for.append(model_id)
        return ScriptedModel(["hello"])

    monkeypatch.setattr(cli, "openrouter_model", fake_model)
    return asked_for


def test_missing_workspace_is_rejected(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
):
    missing = tmp_path / "nowhere"

    with pytest.raises(SystemExit) as exit_info:
        cli.main(["--workspace", str(missing), "--model", "some/model"])

    assert exit_info.value.code == 2
    assert str(missing) in capsys.readouterr().err


def test_missing_openrouter_key_is_rejected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)

    with pytest.raises(SystemExit) as exit_info:
        cli.main(["--workspace", str(tmp_path), "--model", "some/model"])

    assert exit_info.value.code == 2
    assert "OPENROUTER_API_KEY" in capsys.readouterr().err


def test_missing_tavily_key_is_rejected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
):
    monkeypatch.delenv("TAVILY_API_KEY")

    with pytest.raises(SystemExit) as exit_info:
        cli.main(["--workspace", str(tmp_path), "--model", "some/model"])

    assert exit_info.value.code == 2
    assert "TAVILY_API_KEY" in capsys.readouterr().err


def test_blank_task_is_rejected(tmp_path: Path, capsys: pytest.CaptureFixture[str]):

    with pytest.raises(SystemExit) as exit_info:
        cli.main(["--workspace", str(tmp_path), "--model", "some/model", "  "])

    assert exit_info.value.code == 2
    assert "task" in capsys.readouterr().err


def test_task_prints_the_reply_and_exits_without_reading_input(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
):
    monkeypatch.setattr(
        cli, "openrouter_model", lambda model_id, tools: ScriptedModel(["hello"])
    )
    monkeypatch.setattr("builtins.input", pytest.fail)

    code = cli.main(
        ["--workspace", str(tmp_path), "--model", "some/model", "say hello"]
    )

    captured = capsys.readouterr()
    assert code == 0
    assert captured.out == "hello\n"
    assert "Starting the container..." in captured.err


def test_ctrl_c_while_waiting_for_input_exits_with_130(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):

    def interrupt(prompt: str = "") -> str:
        raise KeyboardInterrupt

    monkeypatch.setattr("builtins.input", interrupt)

    assert cli.main(["--workspace", str(tmp_path), "--model", "some/model"]) == 130


def test_ctrl_c_stops_a_streaming_reply_straight_away(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    slow_reply = StreamingModel(
        messages=iter([AIMessage("one two three four five six seven eight")]),
        streaming=True,
        delay_seconds=0.5,
    )
    monkeypatch.setattr(cli, "openrouter_model", lambda model_id, tools: slow_reply)
    key_press = threading.Timer(0.3, _thread.interrupt_main)
    started = time.monotonic()

    key_press.start()
    code = cli.main(["--workspace", str(tmp_path), "--model", "some/model", "talk"])

    assert code == 130
    assert time.monotonic() - started < 2  # the full reply takes about 8 seconds


def print_after_use_utf8_output(
    text_literal: str,
) -> subprocess.CompletedProcess[bytes]:
    """Print a Python string literal, piped, on a console that defaults to cp1252."""
    code = f"from mini_harness import cli; cli.use_utf8_output(); print({text_literal})"
    env = {**os.environ, "PYTHONIOENCODING": "cp1252"}
    return subprocess.run(
        [sys.executable, "-c", code], env=env, capture_output=True, check=False
    )


def test_piped_output_accepts_emoji():
    result = print_after_use_utf8_output("'\\U0001f600'")

    assert result.returncode == 0, result.stderr.decode()
    assert result.stdout.decode("utf-8").strip() == "\U0001f600"


def test_piped_output_survives_a_lone_surrogate():
    result = print_after_use_utf8_output("'a\\ud800b'")

    assert result.returncode == 0, result.stderr.decode()
    assert result.stdout.decode("utf-8").strip() == "a?b"


def test_max_steps_below_one_is_rejected(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
):

    with pytest.raises(SystemExit) as exit_info:
        cli.main(
            ["--workspace", str(tmp_path), "--model", "m", "--max-steps", "0", "hi"]
        )

    assert exit_info.value.code == 2
    assert "--max-steps" in capsys.readouterr().err


def test_max_steps_limits_the_agent(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
):
    endless = ScriptedModel([call_tools(("list_files", {})) for _ in range(5)])
    monkeypatch.setattr(cli, "openrouter_model", lambda model_id, tools: endless)

    cli.main(["--workspace", str(tmp_path), "--model", "m", "--max-steps", "2", "look"])

    assert len(endless.received) == 2
    assert "step limit reached" in capsys.readouterr().out


def test_the_agent_can_read_files_in_the_workspace(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
):
    (tmp_path / "notes.txt").write_text("remember the milk")
    model = ScriptedModel([call_tools(("read_file", {"path": "notes.txt"})), "done"])
    monkeypatch.setattr(cli, "openrouter_model", lambda model_id, tools: model)

    cli.main(["--workspace", str(tmp_path), "--model", "m", "read it"])

    assert "remember the milk" in capsys.readouterr().out


def test_model_comes_from_the_environment(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, models_asked_for: list[str]
):
    monkeypatch.setenv("MODEL", "env/model")

    cli.main(["--workspace", str(tmp_path), "say hello"])

    assert models_asked_for == ["env/model"]


def test_model_flag_wins_over_the_environment(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, models_asked_for: list[str]
):
    monkeypatch.setenv("MODEL", "env/model")

    cli.main(["--workspace", str(tmp_path), "--model", "flag/model", "say hello"])

    assert models_asked_for == ["flag/model"]


def test_missing_model_is_rejected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
):
    monkeypatch.delenv("MODEL", raising=False)

    with pytest.raises(SystemExit) as exit_info:
        cli.main(["--workspace", str(tmp_path), "say hello"])

    assert exit_info.value.code == 2
    error = capsys.readouterr().err
    assert "--model" in error
    assert "MODEL environment variable" in error


def test_container_defaults_to_no_network(
    tmp_path: Path, fake_docker: FakeDocker, monkeypatch: pytest.MonkeyPatch
):
    model = ScriptedModel(["hello"])
    monkeypatch.setattr(cli, "openrouter_model", lambda model_id, tools: model)

    cli.main(["--workspace", str(tmp_path), "--model", "m", "hi"])

    assert fake_docker.starts == [(tmp_path.resolve(), "python:3.13-slim", False)]
    assert "network is off" in str(model.received[0][0].content)


def test_network_and_image_flags(
    tmp_path: Path, fake_docker: FakeDocker, monkeypatch: pytest.MonkeyPatch
):
    model = ScriptedModel(["hello"])
    monkeypatch.setattr(cli, "openrouter_model", lambda model_id, tools: model)

    cli.main(
        [
            "--workspace",
            str(tmp_path),
            "--model",
            "m",
            "--network",
            "--image",
            "x:1",
            "hi",
        ]
    )

    assert fake_docker.starts == [(tmp_path.resolve(), "x:1", True)]
    assert "network is on" in str(model.received[0][0].content)


def test_the_agent_can_run_bash(
    tmp_path: Path,
    fake_docker: FakeDocker,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
):
    fake_docker.result = CommandResult(0, "fizz\n", False)
    model = ScriptedModel(
        [call_tools(("bash", {"command": "python fizzbuzz.py"})), "ok"]
    )
    monkeypatch.setattr(cli, "openrouter_model", lambda model_id, tools: model)

    cli.main(["--workspace", str(tmp_path), "--model", "m", "run it"])

    assert "fizz" in capsys.readouterr().out


def test_container_is_removed_after_ctrl_c(
    tmp_path: Path, fake_docker: FakeDocker, monkeypatch: pytest.MonkeyPatch
):

    def interrupt(prompt: str = "") -> str:
        assert fake_docker.running
        raise KeyboardInterrupt

    monkeypatch.setattr("builtins.input", interrupt)

    assert cli.main(["--workspace", str(tmp_path), "--model", "m"]) == 130
    assert not fake_docker.running


def test_a_workspace_with_git_is_refused_before_the_container_starts(
    tmp_path: Path, fake_docker: FakeDocker, capsys: pytest.CaptureFixture[str]
):
    (tmp_path / "sub" / ".git").mkdir(parents=True)

    code = cli.main(["--workspace", str(tmp_path), "--model", "m", "hi"])

    assert code == 1
    assert fake_docker.starts == []
    error = capsys.readouterr().err
    assert error.splitlines() == [
        f"mini-harness: the workspace contains a git repository: {tmp_path / 'sub' / '.git'}",
        "The agent's commands could change or delete it, so mini-harness won't start here.",
        "Use a folder without .git, or a copy of the project with .git removed.",
    ]


def run_in_git_folder(
    workspace: Path, fake_docker: FakeDocker, capsys: pytest.CaptureFixture[str]
) -> None:
    code = cli.main(["--workspace", str(workspace), "--model", "m", "hi"])

    assert code == 1
    assert fake_docker.starts == []
    error = capsys.readouterr().err
    assert error.splitlines() == [
        f"mini-harness: the workspace is inside a .git folder: {workspace.resolve()}",
        "The agent's commands could change or delete the repository, so mini-harness won't start here.",
        "Use a folder outside .git.",
    ]


@pytest.mark.parametrize("inside", [".git", ".GIT/hooks"])
def test_a_workspace_inside_a_git_folder_is_refused(
    inside: str,
    tmp_path: Path,
    fake_docker: FakeDocker,
    capsys: pytest.CaptureFixture[str],
):
    workspace = tmp_path / inside
    workspace.mkdir(parents=True)

    run_in_git_folder(workspace, fake_docker, capsys)


def test_a_workspace_that_is_a_junction_to_a_git_folder_is_refused(
    tmp_path: Path, fake_docker: FakeDocker, capsys: pytest.CaptureFixture[str]
):
    (tmp_path / ".git").mkdir()
    make_junction(link=tmp_path / "link", target=tmp_path / ".git")

    run_in_git_folder(tmp_path / "link", fake_docker, capsys)


@pytest.mark.parametrize("name", ["x.git", ".github"])
def test_a_workspace_whose_name_only_looks_like_git_starts(
    name: str, tmp_path: Path, fake_docker: FakeDocker
):
    workspace = tmp_path / name
    workspace.mkdir()

    assert cli.main(["--workspace", str(workspace), "--model", "m", "hi"]) == 0
    assert len(fake_docker.starts) == 1


def test_ctrl_c_while_looking_for_git_exits_with_130(
    tmp_path: Path, fake_docker: FakeDocker, monkeypatch: pytest.MonkeyPatch
):
    def interrupted(root: Path) -> Path | None:
        raise KeyboardInterrupt

    monkeypatch.setattr(cli, "find_git", interrupted)

    assert cli.main(["--workspace", str(tmp_path), "--model", "m", "hi"]) == 130
    assert fake_docker.starts == []


def test_a_workspace_with_only_git_lookalikes_starts(
    tmp_path: Path, fake_docker: FakeDocker
):
    (tmp_path / ".gitignore").write_text("")
    (tmp_path / ".github").mkdir()

    assert cli.main(["--workspace", str(tmp_path), "--model", "m", "hi"]) == 0
    assert len(fake_docker.starts) == 1


def test_a_workspace_that_cannot_be_checked_for_git_is_refused(
    tmp_path: Path,
    fake_docker: FakeDocker,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
):
    def cannot_read(root: Path) -> Path | None:
        raise PermissionError("access denied")

    monkeypatch.setattr(cli, "find_git", cannot_read)

    code = cli.main(["--workspace", str(tmp_path), "--model", "m", "hi"])

    assert code == 1
    assert fake_docker.starts == []
    error = capsys.readouterr().err
    assert "could not check the workspace for .git" in error
    assert "access denied" in error
    assert "Traceback" not in error


def test_container_start_failure_exits_with_1_and_no_traceback(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
):

    def failing_docker(workspace: Path, image: str, network: bool) -> Sandbox:
        raise SandboxStartError("pull access denied for x")

    monkeypatch.setattr(cli, "docker_sandbox", failing_docker)

    code = cli.main(["--workspace", str(tmp_path), "--model", "m", "hi"])

    assert code == 1
    error = capsys.readouterr().err
    assert "pull access denied for x" in error
    assert "Traceback" not in error


def test_the_agent_can_search_the_web(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    search = FakeSearch(
        {
            "results": [
                {"title": "Python", "url": "https://python.org", "content": "3.14"}
            ]
        }
    )
    created_with: list[str] = []

    def fake_client(api_key: str) -> FakeSearch:
        created_with.append(api_key)
        return search

    monkeypatch.setattr(cli, "TavilyClient", fake_client)
    model = ScriptedModel(
        [call_tools(("web_search", {"query": "python release"})), "ok"]
    )
    monkeypatch.setattr(cli, "openrouter_model", lambda model_id, tools: model)

    cli.main(["--workspace", str(tmp_path), "--model", "m", "look it up"])

    assert created_with == ["test-tavily-key"]
    assert search.searches == [("python release", 5)]
    assert "https://python.org" in str(model.received[1][-1].content)


def test_search_key_with_a_stray_line_ending_reaches_the_client_clean(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setenv("TAVILY_API_KEY", "tvly-secret\r\n")
    created_with: list[str] = []

    def fake_client(api_key: str) -> FakeSearch:
        created_with.append(api_key)
        return FakeSearch()

    monkeypatch.setattr(cli, "TavilyClient", fake_client)
    monkeypatch.setattr(
        cli, "openrouter_model", lambda model_id, tools: ScriptedModel(["hello"])
    )

    cli.main(["--workspace", str(tmp_path), "--model", "m", "hi"])

    assert created_with == ["tvly-secret"]


def test_openrouter_key_with_a_stray_line_ending_is_clean_when_the_model_is_built(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-secret\r\n")
    seen: list[str | None] = []

    def fake_model(model_id: str, tools=(), stop=()):
        seen.append(os.environ.get("OPENROUTER_API_KEY"))
        return ScriptedModel(["hello"])

    monkeypatch.setattr(cli, "openrouter_model", fake_model)

    cli.main(["--workspace", str(tmp_path), "--model", "m", "hi"])

    assert seen == ["sk-or-secret"]


@pytest.mark.parametrize("variable", ["OPENROUTER_API_KEY", "TAVILY_API_KEY"])
def test_blank_key_is_reported_as_not_set(
    variable: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
):
    monkeypatch.setenv(variable, " \r\n")

    with pytest.raises(SystemExit) as exit_info:
        cli.main(["--workspace", str(tmp_path), "--model", "m", "hi"])

    assert exit_info.value.code == 2
    assert f"{variable} is not set" in capsys.readouterr().err


# --- --mode codeact ---


def test_the_mode_defaults_to_react(
    tmp_path: Path, fake_docker: FakeDocker, fake_code_docker: FakeCodeDocker
):
    cli.main(["--workspace", str(tmp_path), "--model", "m", "hi"])

    assert len(fake_docker.starts) == 1
    assert fake_code_docker.starts == []


def test_an_unknown_mode_is_rejected(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
):
    with pytest.raises(SystemExit) as exit_info:
        cli.main(["--workspace", str(tmp_path), "--model", "m", "--mode", "x", "hi"])

    assert exit_info.value.code == 2
    assert "--mode" in capsys.readouterr().err


def test_codeact_mode_runs_the_models_code_in_the_code_container_only(
    tmp_path: Path,
    fake_docker: FakeDocker,
    fake_code_docker: FakeCodeDocker,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
):
    fake_code_docker.results = [CodeResult("1024\n", "", None, None)]
    model = ScriptedModel(
        [
            ends_normally("Compute.\n```python run\nprint(2**10)\n```"),
            ends_normally("ok"),
        ]
    )
    monkeypatch.setattr(
        cli, "openrouter_model", lambda model_id, tools=(), stop=(): model
    )

    code = cli.main(
        ["--workspace", str(tmp_path), "--model", "m", "--mode", "codeact", "go"]
    )

    assert code == 0
    assert fake_docker.starts == []
    assert fake_code_docker.starts == [(tmp_path.resolve(), "python:3.13-slim", False)]
    assert fake_code_docker.session is not None
    assert fake_code_docker.session.runs == [("python", "print(2**10)")]
    assert capsys.readouterr().out.endswith("ok\n")


def test_codeact_mode_sends_the_code_prompt_and_offers_no_tools(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    model = ScriptedModel([ends_normally("hello")])
    tools_offered: list[object] = []

    def fake_model(model_id: str, tools=(), stop=()):
        tools_offered.extend(tools)
        return model

    monkeypatch.setattr(cli, "openrouter_model", fake_model)

    cli.main(["--workspace", str(tmp_path), "--model", "m", "--mode", "codeact", "hi"])

    assert tools_offered == []
    assert "python run" in str(model.received[0][0].content)
    assert "network is" not in str(model.received[0][0].content)


def test_codeact_mode_passes_the_network_and_image_flags(
    tmp_path: Path, fake_code_docker: FakeCodeDocker
):
    cli.main(
        [
            "--workspace",
            str(tmp_path),
            "--model",
            "m",
            "--mode",
            "codeact",
            "--network",
            "--image",
            "x:1",
            "hi",
        ]
    )

    assert fake_code_docker.starts == [(tmp_path.resolve(), "x:1", True)]


def test_the_code_container_is_removed_after_ctrl_c(
    tmp_path: Path, fake_code_docker: FakeCodeDocker, monkeypatch: pytest.MonkeyPatch
):
    def interrupt(prompt: str = "") -> str:
        assert fake_code_docker.running
        raise KeyboardInterrupt

    monkeypatch.setattr("builtins.input", interrupt)

    code = cli.main(["--workspace", str(tmp_path), "--model", "m", "--mode", "codeact"])

    assert code == 130
    assert not fake_code_docker.running


def test_codeact_mode_refuses_a_workspace_with_git(
    tmp_path: Path, fake_code_docker: FakeCodeDocker
):
    (tmp_path / ".git").mkdir()

    code = cli.main(
        ["--workspace", str(tmp_path), "--model", "m", "--mode", "codeact", "hi"]
    )

    assert code == 1
    assert fake_code_docker.starts == []


def test_codeact_mode_shows_each_block_and_its_result(
    tmp_path: Path,
    fake_code_docker: FakeCodeDocker,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
):
    fake_code_docker.results = [CodeResult("1024\n", "", None, None)]
    model = ScriptedModel(
        [ends_normally("Compute.\n```python run\nprint(2**10)\n```"), "ok"]
    )
    monkeypatch.setattr(
        cli, "openrouter_model", lambda model_id, tools=(), stop=(): model
    )

    cli.main(["--workspace", str(tmp_path), "--model", "m", "--mode", "codeact", "go"])

    assert "[run] python, 1 line\n      stdout: 1024\n" in capsys.readouterr().out


def test_codeact_mode_prints_a_final_answer_once(
    tmp_path: Path,
    fake_code_docker: FakeCodeDocker,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
):
    fake_code_docker.results = [CodeResult("", "", None, "the answer")]
    model = ScriptedModel(
        [ends_normally("Done.\n```python run\nFINAL('the answer')\n```")]
    )
    monkeypatch.setattr(
        cli, "openrouter_model", lambda model_id, tools=(), stop=(): model
    )

    cli.main(["--workspace", str(tmp_path), "--model", "m", "--mode", "codeact", "go"])

    assert capsys.readouterr().out.endswith("[run] python, 1 line\nthe answer\n")


def test_codeact_mode_searches_with_the_tavily_key_and_shows_each_query(
    tmp_path: Path,
    fake_code_docker: FakeCodeDocker,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
):
    fake_code_docker.results = [CodeResult("", "", None, None)]
    fake_code_docker.searches = [("python release", 3)]
    search = FakeSearch()
    created_with: list[str] = []

    def fake_client(api_key: str) -> FakeSearch:
        created_with.append(api_key)
        return search

    monkeypatch.setattr(cli, "TavilyClient", fake_client)
    model = ScriptedModel([ends_normally("Look.\n```python run\npass\n```"), "ok"])
    monkeypatch.setattr(
        cli, "openrouter_model", lambda model_id, tools=(), stop=(): model
    )

    cli.main(["--workspace", str(tmp_path), "--model", "m", "--mode", "codeact", "go"])

    assert created_with == ["test-tavily-key"]
    assert search.searches == [("python release", 3)]
    assert "[run] python, 1 line\n      search: python release\n" in (
        capsys.readouterr().out
    )


def streams_reasoning(monkeypatch: pytest.MonkeyPatch) -> None:
    model = ReasoningModel(
        messages=iter([]), streaming=True, reasoning="Thinking.", answer="Done."
    )
    monkeypatch.setattr(
        cli, "openrouter_model", lambda model_id, tools=(), stop=(): model
    )


def test_codeact_mode_shows_a_thinking_line_for_the_reasoning(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
):
    streams_reasoning(monkeypatch)

    cli.main(["--workspace", str(tmp_path), "--model", "m", "--mode", "codeact", "go"])

    assert capsys.readouterr().out == "thinking...\nDone.\n"


def test_react_mode_does_not_show_the_reasoning(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
):
    streams_reasoning(monkeypatch)

    cli.main(["--workspace", str(tmp_path), "--model", "m", "go"])

    assert capsys.readouterr().out == "Done.\n"


def test_codeact_mode_asks_the_model_to_stop_before_an_invented_result(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    stops: list[object] = []

    def fake_model(model_id: str, tools=(), stop=()):
        stops.extend(stop)
        return ScriptedModel(["hello"])

    monkeypatch.setattr(cli, "openrouter_model", fake_model)

    cli.main(["--workspace", str(tmp_path), "--model", "m", "--mode", "codeact", "hi"])

    assert stops == [STOP_SEQUENCE]


def test_react_mode_sends_no_stop_sequence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    stops: list[object] = []

    def fake_model(model_id: str, tools=(), stop=()):
        stops.extend(stop)
        return ScriptedModel(["hello"])

    monkeypatch.setattr(cli, "openrouter_model", fake_model)

    cli.main(["--workspace", str(tmp_path), "--model", "m", "hi"])

    assert stops == []


def test_the_mode_help_says_codeact_writes_python_bash_and_awk(
    capsys: pytest.CaptureFixture[str],
):
    with pytest.raises(SystemExit):
        cli.parse_args(["--help"])

    help_text = capsys.readouterr().out
    assert "bash" in help_text
    assert "awk" in help_text
