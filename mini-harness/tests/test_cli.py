import os
import subprocess
import sys
from pathlib import Path

import pytest

from mini_harness import cli


def test_missing_workspace_is_rejected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
):
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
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


def test_ctrl_c_exits_with_130(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")

    def interrupt(prompt: str = "") -> str:
        raise KeyboardInterrupt

    monkeypatch.setattr("builtins.input", interrupt)

    assert cli.main(["--workspace", str(tmp_path), "--model", "some/model"]) == 130


def test_piped_output_accepts_emoji():
    code = "from mini_harness import cli; cli.use_utf8_output(); print('\\U0001f600')"
    env = {**os.environ, "PYTHONIOENCODING": "cp1252"}

    result = subprocess.run(
        [sys.executable, "-c", code], env=env, capture_output=True, check=False
    )

    assert result.returncode == 0, result.stderr.decode()
    assert result.stdout.decode("utf-8").strip() == "\U0001f600"
