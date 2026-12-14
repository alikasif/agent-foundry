import os
import socket
import subprocess
import sys
import webbrowser
from pathlib import Path
from typing import ClassVar

import pytest

from tiny_transformer.cli import main, pick_port

PROJECT = Path(__file__).parents[1]
LONG_PROMPT = " ".join(["the"] * 16)


def raise_end_of_input(prompt: str = "") -> str:
    raise EOFError


def raise_ctrl_c(prompt: str = "") -> str:
    raise KeyboardInterrupt


def test_demo_prints_on_legacy_console():
    # PYTHONIOENCODING=cp1252 makes the output a Windows console that cannot print
    # the bar character. The demo must still work.
    env = {**os.environ, "PYTHONIOENCODING": "cp1252"}
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "from tiny_transformer.cli import main; main()",
            "demo",
            "--no-pause",
        ],
        env=env,
        capture_output=True,
        check=False,
        cwd=PROJECT,
    )
    assert result.returncode == 0, result.stderr.decode("utf-8", errors="replace")
    output = result.stdout.decode("utf-8")
    assert "STEP 8/8" in output
    assert "█" in output


@pytest.mark.parametrize("prompt", ["germany", "", LONG_PROMPT])
def test_bad_prompt_is_one_line(prompt: str, capsys: pytest.CaptureFixture[str]):
    with pytest.raises(SystemExit) as stopped:
        main(["demo", prompt, "--no-pause"])
    assert stopped.value.code == 2
    error = capsys.readouterr().err
    assert "Traceback" not in error
    assert len(error.strip().splitlines()) == 1


def test_missing_checkpoint(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    missing = tmp_path / "nothing.pt"
    with pytest.raises(SystemExit) as stopped:
        main(["demo", "--no-pause", "--checkpoint", str(missing)])
    assert stopped.value.code == 2
    error = capsys.readouterr().err
    assert "tiny train" in error
    assert "Traceback" not in error


@pytest.mark.parametrize("stop", [raise_end_of_input, raise_ctrl_c])
def test_quitting_at_a_pause_is_quiet(
    stop, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
):
    monkeypatch.setattr("builtins.input", stop)
    main(["demo"])  # returns normally: exit code 0
    captured = capsys.readouterr()
    assert "STEP 1/8" in captured.out
    assert "STEP 2/8" not in captured.out
    assert "Traceback" not in captured.err
    assert captured.err == ""


class FakeTimer:
    """Stands in for threading.Timer: records the call and never fires."""

    started: ClassVar[list[tuple]] = []

    def __init__(self, delay, function, args):
        self.call = (delay, function, args)

    def start(self) -> None:
        FakeTimer.started.append(self.call)


@pytest.fixture
def served(monkeypatch: pytest.MonkeyPatch) -> dict:
    """Replace uvicorn and the browser timer; return what `tiny serve` passed on."""
    calls: dict = {}
    FakeTimer.started = []
    monkeypatch.setattr("uvicorn.run", lambda app, **kwargs: calls.update(kwargs))
    monkeypatch.setattr("threading.Timer", FakeTimer)
    return calls


def test_serve_calls_uvicorn(served: dict):
    main(["serve", "--no-open"])
    assert served["host"] == "127.0.0.1"
    assert isinstance(served["port"], int)


def test_serve_opens_the_browser_unless_told_not_to(served: dict):
    main(["serve", "--no-open"])
    assert FakeTimer.started == []
    main(["serve"])
    assert len(FakeTimer.started) == 1
    delay, function, args = FakeTimer.started[0]
    assert delay == 1.0
    assert function is webbrowser.open
    assert args == [f"http://127.0.0.1:{served['port']}"]


def test_serve_missing_checkpoint_fails(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
):
    missing = tmp_path / "nothing.pt"
    with pytest.raises(SystemExit) as stopped:
        main(["serve", "--no-open", "--checkpoint", str(missing)])
    assert stopped.value.code == 2
    error = capsys.readouterr().err
    assert "tiny train" in error
    assert "Traceback" not in error


def test_pick_port_keeps_a_free_port():
    taken = socket.socket()
    taken.bind(("127.0.0.1", 0))
    free = taken.getsockname()[1]
    taken.close()
    assert pick_port(free) == free


def test_pick_port_falls_back_when_busy():
    busy = socket.socket()
    busy.bind(("127.0.0.1", 0))
    try:
        port = busy.getsockname()[1]
        chosen = pick_port(port)
        assert chosen != port
        assert chosen > 0
    finally:
        busy.close()


@pytest.mark.parametrize("port", ["0", "-1", "65536", "99999999999999999999", "abc"])
def test_serve_rejects_a_bad_port(port: str, capsys: pytest.CaptureFixture[str]):
    with pytest.raises(SystemExit) as stopped:
        main(["serve", "--no-open", "--port", port])
    assert stopped.value.code == 2
    error = capsys.readouterr().err
    assert "port" in error
    assert "1 to 65535" in error or "not a number" in error
    assert "Traceback" not in error
    assert "OverflowError" not in error


@pytest.mark.parametrize("port", ["1", "8000", "65535"])
def test_serve_accepts_ports_in_range(port: str, served: dict):
    main(["serve", "--no-open", "--port", port])
    assert isinstance(served["port"], int)
