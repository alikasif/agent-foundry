import os
import subprocess
import sys
from pathlib import Path

import pytest

from tiny_transformer.cli import main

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
