"""The command line. No Docker, no model, no real ``.env``, no ``~/.sih``."""

import json
import os
import runpy
from pathlib import Path

import pytest

from harness import cli
from harness.memory.keys import project_key
from harness.memory.store import MemoryStore, MemoryStoreError
from harness.metering.estimate import History
from harness.metering.pricing import Price
from harness.sandbox.container import SandboxError

KEY = "sk-or-test-0123456789"
PRICE = Price(prompt=1e-6, completion=2e-6, cache_read=1e-7)


class Calls:
    """What ``main`` asked of Docker, the model and the chat."""

    def __init__(self) -> None:
        self.done: list[str] = []
        self.dotenv: list[Path] = []
        self.session: dict = {}
        self.looked_up: list[tuple[str, str]] = []
        self.price: Price | None = PRICE
        self.chat_price: Price | None = None
        self.chat_history: History | None = None
        self.chat_memory: tuple = (None, None)
        self.chat_commands: list[str] = []


@pytest.fixture
def calls(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Calls:
    found = Calls()
    monkeypatch.setattr(cli, "PROJECT", tmp_path / "harness project")
    monkeypatch.setattr(cli, "SESSIONS", tmp_path / "sessions")
    monkeypatch.setattr(cli, "MEMORY_DB", tmp_path / "memory.db")
    monkeypatch.setattr(cli, "load_dotenv", found.dotenv.append)
    monkeypatch.setenv("OPENROUTER_API_KEY", KEY)
    monkeypatch.delenv("TAVILY_API_KEY", raising=False)
    monkeypatch.delenv("SIH_SESSIONS", raising=False)

    def ensure_image(image_dir: Path) -> str:
        found.done.append("ensure_image")
        return "img"

    def open_session(llm: object, source: Path, **options: object) -> str:
        found.done.append("open_session")
        found.session = {"source": source, **options}
        return "context"

    def lookup_price(model_id: str, provider: str) -> Price | None:
        found.looked_up.append((model_id, provider))
        return found.price

    def run_chat(
        make_session,
        console,
        trace,
        price=None,
        history=None,
        memory=None,
        project=None,
        extra_commands=(),
    ) -> None:
        found.done.append("run_chat")
        found.chat_commands = [command.name for command in extra_commands]
        found.chat_memory = (memory, project)
        found.chat_price = price
        found.chat_history = history
        make_session()
        trace.write("user", data={"text": f"my key is {KEY}"})

    monkeypatch.setattr(cli, "ensure_image", ensure_image)
    monkeypatch.setattr(cli, "open_session", open_session)
    monkeypatch.setattr(cli, "run_chat", run_chat)
    monkeypatch.setattr(cli, "lookup_price", lookup_price)
    return found


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    path = tmp_path / "work"
    path.mkdir()
    return path


def lines(capsys: pytest.CaptureFixture[str]) -> list[str]:
    out, err = capsys.readouterr()
    assert err == ""
    return out.splitlines()


@pytest.mark.parametrize("network", [True, False])
def test_chat_opens_a_session_on_the_folder(
    calls: Calls, folder: Path, tmp_path: Path, network: bool
) -> None:
    flags = [] if network else ["--no-network"]

    assert cli.main(["chat", str(folder), *flags]) == 0

    assert calls.done == ["ensure_image", "run_chat", "open_session"]
    memory = {"memory", "project", "redact"}
    assert {k: v for k, v in calls.session.items() if k not in memory} == {
        "source": folder.resolve(),
        "network": network,
        "image_dir": cli.PROJECT / "image",
        "sessions_dir": tmp_path / "sessions",
        "search": None,
    }


def test_sih_sessions_says_where_the_copies_go(
    calls: Calls, folder: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SIH_SESSIONS", str(tmp_path / "elsewhere"))

    assert cli.main(["chat", str(folder)]) == 0

    assert calls.session["sessions_dir"] == tmp_path / "elsewhere"


def test_a_tavily_key_gives_the_session_a_search_function(
    calls: Calls, folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("TAVILY_API_KEY", "tvly-test-0123456789")

    assert cli.main(["chat", str(folder)]) == 0

    assert callable(calls.session["search"])


def test_the_tavily_key_is_redacted_from_the_trace(
    calls: Calls, folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("TAVILY_API_KEY", "tvly-test-0123456789")

    cli.main(["chat", str(folder)])

    (trace,) = (cli.PROJECT / "sessions").iterdir()
    assert "tvly-test-0123456789" not in trace.read_text("utf-8")


def test_the_dotenv_of_the_project_and_no_other_is_loaded(
    calls: Calls, folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(folder)

    cli.main(["chat", "."])

    assert calls.dotenv == [cli.PROJECT / ".env"]


def test_the_trace_is_in_the_project_and_redacted(calls: Calls, folder: Path) -> None:
    cli.main(["chat", str(folder)])

    (trace,) = (cli.PROJECT / "sessions").iterdir()
    assert trace.name.endswith("Z.jsonl")
    written = trace.read_text("utf-8")
    assert KEY not in written
    assert json.loads(written)["data"]["text"] == "my key is [redacted]"


@pytest.mark.parametrize("which", ["home", "missing", "root"])
def test_a_refused_folder_is_one_line_and_nothing_starts(
    calls: Calls,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    which: str,
) -> None:
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setattr(Path, "home", lambda: home)
    folder = {
        "home": home,
        "missing": tmp_path / "missing [bold]",
        "root": Path(tmp_path.anchor),
    }[which]

    assert cli.main(["chat", str(folder)]) == 2

    (line,) = lines(capsys)
    assert line.startswith("sih: ")
    assert calls.done == []
    assert calls.dotenv == []
    assert not cli.PROJECT.exists()
    assert not cli.SESSIONS.exists()


def test_no_api_key_is_one_line(
    calls: Calls,
    folder: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.delenv("OPENROUTER_API_KEY")

    assert cli.main(["chat", str(folder)]) == 2

    (line,) = lines(capsys)
    assert "OPENROUTER_API_KEY" in line
    assert calls.done == []


def test_the_key_may_come_from_the_dotenv(
    calls: Calls, folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("OPENROUTER_API_KEY")
    monkeypatch.setattr(
        cli, "load_dotenv", lambda path: os.environ.update(OPENROUTER_API_KEY=KEY)
    )

    assert cli.main(["chat", str(folder)]) == 0


@pytest.mark.parametrize(
    ("where", "error"),
    [
        ("ensure_image", SandboxError("docker was not found on PATH")),
        ("ensure_image", SandboxError("image build failed: no\ndaemon")),
        ("ensure_image", FileNotFoundError("no Dockerfile")),
        ("run_chat", SandboxError("container did not start: no")),
    ],
)
def test_a_setup_problem_is_one_line_and_no_traceback(
    calls: Calls,
    folder: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    where: str,
    error: Exception,
) -> None:
    def fail(*args: object, **options: object) -> None:
        raise error

    monkeypatch.setattr(cli, where, fail)

    assert cli.main(["chat", str(folder)]) == 2

    last = lines(capsys)[-1]
    assert last == "sih: " + " ".join(str(error).split())


def test_what_blocks_is_said_first(
    calls: Calls, folder: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    cli.main(["chat", str(folder)])

    out = capsys.readouterr().out.replace("\n", "")
    assert out.index("building the sandbox image") < out.index("copying ")
    assert folder.name in out


def test_ctrl_c_during_setup_is_no_traceback(
    calls: Calls,
    folder: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    def press(*args: object) -> None:
        raise KeyboardInterrupt

    monkeypatch.setattr(cli, "ensure_image", press)

    assert cli.main(["chat", str(folder)]) == 130

    assert lines(capsys)[-1] == "sih: interrupted"


def test_the_module_runs_the_command_line(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cli, "main", lambda: 7)

    with pytest.raises(SystemExit) as stopped:
        runpy.run_module("harness", run_name="__main__")

    assert stopped.value.code == 7


def test_the_price_is_looked_up_once_for_the_pinned_provider_and_given_to_the_chat(
    calls: Calls,
    folder: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv("SIH_MODEL", "a/b")
    monkeypatch.setenv("SIH_PROVIDER", "acme")

    assert cli.main(["chat", str(folder)]) == 0

    assert calls.looked_up == [("a/b", "acme")]
    assert calls.chat_price == PRICE
    assert "price unknown" not in capsys.readouterr().out


def test_an_unknown_price_is_one_line_and_the_chat_starts(
    calls: Calls, folder: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    calls.price = None

    assert cli.main(["chat", str(folder)]) == 0

    assert calls.chat_price is None
    assert "run_chat" in calls.done
    said = [
        line for line in capsys.readouterr().out.splitlines() if "price unknown" in line
    ]
    assert len(said) == 1
    assert "$?" in said[0]


def test_the_chat_learns_from_the_traces_of_the_project(
    calls: Calls, folder: Path
) -> None:
    traces = cli.PROJECT / "sessions"
    traces.mkdir(parents=True)
    turn = {
        "planned_steps": 2,
        "calls": 4,
        "prompt": 8_000,
        "cached": 6_000,
        "output": 400,
        "seconds": 8,
    }
    record = {"kind": "turn", "data": turn}
    (traces / "20260101T000000000000Z.jsonl").write_text(json.dumps(record))

    assert cli.main(["chat", str(folder)]) == 0

    assert calls.chat_history is not None
    assert calls.chat_history.past_turns == 1
    assert calls.chat_history.calls_per_step == 2.0


def test_no_traces_yet_is_no_history_and_the_chat_starts(
    calls: Calls, folder: Path
) -> None:
    assert cli.main(["chat", str(folder)]) == 0

    assert calls.chat_history is None
    assert calls.done[-2:] == ["run_chat", "open_session"]


def test_the_session_gets_the_memory_of_the_project_and_a_redactor(
    calls: Calls, folder: Path, tmp_path: Path
) -> None:
    assert cli.main(["chat", str(folder)]) == 0

    assert isinstance(calls.session["memory"], MemoryStore)
    assert (tmp_path / "memory.db").exists()
    assert calls.session["project"] == project_key(folder.resolve())
    assert calls.session["redact"](f"my key is {KEY}") == "my key is [redacted]"


def test_the_chat_gets_the_same_memory_and_project_for_its_commands(
    calls: Calls, folder: Path
) -> None:
    assert cli.main(["chat", str(folder)]) == 0

    memory, project = calls.chat_memory
    assert memory is calls.session["memory"]
    assert project == calls.session["project"] == project_key(folder.resolve())


def test_the_memory_is_closed_when_the_chat_ends(calls: Calls, folder: Path) -> None:
    cli.main(["chat", str(folder)])

    with pytest.raises(MemoryStoreError):
        calls.session["memory"].count("key", "global")


def test_a_memory_that_cannot_be_opened_is_one_line_and_the_chat_goes_on(
    calls: Calls,
    folder: Path,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    (tmp_path / "memory.db").mkdir()

    assert cli.main(["chat", str(folder)]) == 0

    assert "run_chat" in calls.done
    assert calls.session["memory"] is None
    said = [
        line for line in capsys.readouterr().out.splitlines() if "unavailable" in line
    ]
    assert len(said) == 1
    assert "without memory" in said[0]


def test_the_chat_gets_the_goal_command(calls: Calls, folder: Path) -> None:
    assert cli.main(["chat", str(folder)]) == 0

    assert calls.chat_commands == ["/goal"]
