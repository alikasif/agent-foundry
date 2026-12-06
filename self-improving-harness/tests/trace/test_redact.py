from harness.trace.redact import REDACTED, env_secrets, redact
from harness.trace.writer import TraceWriter


def test_the_openrouter_key_is_a_secret(monkeypatch) -> None:
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-0123456789")

    assert env_secrets() == ["sk-or-0123456789"]


def test_an_unset_key_is_no_secret(monkeypatch) -> None:
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)

    assert env_secrets() == []


def test_longer_secrets_go_first_and_short_ones_are_ignored() -> None:
    secrets = ["abcdefgh", "abcdefgh-more", "abc"]

    assert redact("abcdefgh-more abc", secrets) == f"{REDACTED} abc"


def test_the_tavily_key_is_a_secret(monkeypatch) -> None:
    monkeypatch.setenv("TAVILY_API_KEY", "tvly-0123456789")
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)

    assert env_secrets() == ["tvly-0123456789"]


def test_a_trace_record_with_the_tavily_key_is_redacted(monkeypatch, tmp_path) -> None:
    monkeypatch.setenv("TAVILY_API_KEY", "tvly-0123456789")
    path = tmp_path / "trace.jsonl"

    TraceWriter(path, env_secrets()).write(
        "tool_call", data={"text": "Authorization: Bearer tvly-0123456789"}
    )

    written = path.read_text(encoding="utf-8")
    assert "tvly-0123456789" not in written
    assert REDACTED in written
