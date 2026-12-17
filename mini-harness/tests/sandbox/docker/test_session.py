import _thread
import json
import re
import subprocess
import sys
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest

from mini_harness.sandbox.base import CodeResult, SearchReply
from mini_harness.sandbox.docker import session as session_module
from mini_harness.sandbox.docker.container import SandboxStartError
from mini_harness.sandbox.docker.session import (
    DRIVER_SOURCE,
    DockerCodeSession,
    Done,
    Link,
    Ready,
    SearchRequest,
    docker_code_session,
)

IMAGE = "python:3.13-slim"
IMAGE_WITHOUT_PYTHON = "debian:bookworm-slim"
WINDOWS_COMMAND_LINE_LIMIT = 20_000  # the real limit is about 32,000
TEN_MB = 10 * 1024 * 1024
RESTARTED = "The session was restarted: variables and installed packages are gone."
TIMEOUT = 60  # seconds; the blocks that pass it are not meant to reach it


def no_search(query: str, max_results: int) -> SearchReply:
    """The search of a block that is not meant to search."""
    raise AssertionError(f"unexpected search: {query!r}")


def test_the_driver_source_fits_on_a_windows_command_line():
    assert len(DRIVER_SOURCE) < WINDOWS_COMMAND_LINE_LIMIT


# --- Link, against a stand-in for the driver ---


@contextmanager
def fake_driver(script: str) -> Iterator[Link]:
    """A process that runs this Python script where the driver would be."""
    with subprocess.Popen(
        [sys.executable, "-c", script],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    ) as process:
        link = Link(process)
        try:
            yield link
        finally:
            link.close()


def prints(line: str) -> str:
    """A script that prints this one line and ends."""
    return f"print({line!r})"


def test_a_ready_message_is_read():
    with fake_driver(prints('{"type": "ready"}')) as link:
        assert link.receive() == Ready(type="ready")


def test_a_driver_that_starts_with_plain_text_is_a_start_error_quoting_it():
    text = "OCI runtime exec failed: exec: python3: executable file not found"
    with (
        fake_driver(prints(text)) as link,
        pytest.raises(SandboxStartError, match=f"sent a bad line: .*{text}"),
    ):
        link.wait_until_ready()


def test_a_lone_surrogate_in_a_message_does_not_make_it_a_bad_line():
    line = (
        r'{"type": "done", "stdout": "a\ud800", "stderr": "", '
        r'"exception": null, "final": null}'
    )
    with fake_driver(prints(line)) as link:
        message = link.receive()

    assert isinstance(message, Done)
    assert message.stdout == "a\ud800"


@pytest.mark.parametrize(
    "line",
    [
        "not json",
        '{"type": "unknown"}',
        '{"type": "done"}',
        '{"type": "done", "stdout": "", "stderr": "", "exception": null}',
    ],
    ids=["not json", "unknown type", "missing fields", "missing final"],
)
def test_a_bad_line_is_an_error_naming_it(line: str):
    with (
        fake_driver(prints(line)) as link,
        pytest.raises(RuntimeError, match="bad line"),
    ):
        link.receive()


def test_a_done_message_carries_what_final_was_called_with():
    line = (
        '{"type": "done", "stdout": "", "stderr": "", "exception": null, "final": "42"}'
    )
    with fake_driver(prints(line)) as link:
        message = link.receive()

    assert isinstance(message, Done)
    assert message.final == "42"


def test_a_search_message_is_read():
    line = '{"type": "search", "query": "cats", "max_results": 3}'
    with fake_driver(prints(line)) as link:
        message = link.receive()

    assert message == SearchRequest(type="search", query="cats", max_results=3)


@pytest.mark.parametrize(
    "line",
    [
        '{"type": "search", "query": "cats", "max_results": "3"}',
        '{"type": "search", "query": "cats", "max_results": true}',
        '{"type": "search", "query": "cats", "max_results": 2.5}',
        '{"type": "search", "query": 5, "max_results": 3}',
        '{"type": "search", "query": "cats"}',
        '{"type": "search", "max_results": 3}',
        '{"type": "search", "query": null, "max_results": 3}',
    ],
    ids=[
        "count is text",
        "count is a bool",
        "count is a float",
        "query is a number",
        "no count",
        "no query",
        "query is null",
    ],
)
def test_a_search_message_of_the_wrong_shape_is_a_bad_line(line: str):
    with (
        fake_driver(prints(line)) as link,
        pytest.raises(RuntimeError, match="bad line"),
    ):
        link.receive()


def test_a_line_over_ten_megabytes_is_an_error():
    script = f"print('x' * {TEN_MB + 10})"
    with fake_driver(script) as link, pytest.raises(RuntimeError, match="10 MB"):
        link.receive()


def test_a_line_of_deeply_nested_json_is_a_bad_line_and_not_a_crash():
    script = "print('[' * 200_000 + ']' * 200_000)"
    with (
        fake_driver(script) as link,
        pytest.raises(RuntimeError, match="bad line"),
    ):
        link.receive()


def test_a_driver_that_floods_the_link_cannot_fill_the_hosts_memory(tmp_path: Path):
    progress = tmp_path / "progress"
    script = f"""
import sys
while True:
    sys.stdout.write("x" * 1_000_000 + "\\n")
    sys.stdout.flush()
    open({str(progress)!r}, "a").write("line\\n")
"""
    with fake_driver(script) as link:
        time.sleep(1)
        written = len(progress.read_text().splitlines())
        closer = threading.Thread(target=link.close)
        closer.start()
        closer.join(timeout=10)

        assert written < 20  # the host stops reading when it has enough queued
        assert not closer.is_alive()


def test_noisy_output_before_ready_is_a_start_error_and_not_a_hang():
    script = (
        "import sys\nsys.stderr.write('x' * 300_000)\nprint('{\"type\": \"ready\"}')"
    )
    with fake_driver(script) as link, pytest.raises(SandboxStartError):
        link.wait_until_ready()


def test_a_first_line_over_ten_megabytes_is_a_start_error():
    script = f"print('x' * {TEN_MB + 10})"
    with fake_driver(script) as link, pytest.raises(SandboxStartError, match="10 MB"):
        link.wait_until_ready()


def test_a_driver_that_ends_before_it_is_ready_is_a_start_error():
    with (
        fake_driver("pass") as link,
        pytest.raises(SandboxStartError, match="did not start"),
    ):
        link.wait_until_ready()


def test_the_end_of_output_is_none():
    with fake_driver("pass") as link:
        assert link.receive() is None


# --- DockerCodeSession, against local processes in place of the driver ---

READY = 'import sys, time\nprint(\'{"type": "ready"}\', flush=True)\n'
DONE = (
    '{"type": "done", "stdout": "ok", "stderr": "", "exception": null, "final": null}'
)
ANSWERS_EVERY_BLOCK = (
    READY + f"for line in sys.stdin:\n    print({DONE!r}, flush=True)\n"
)
SAYS_NOTHING = READY + "time.sleep(60)\n"


def after_the_block(reply: str) -> str:
    """A driver that sends this one line when it is sent a block, then waits.

    `reply` is a Python expression, so that a long line need not be on a command line.
    """
    return READY + f"sys.stdin.readline()\nprint({reply}, flush=True)\ntime.sleep(60)\n"


class LocalSession(DockerCodeSession):
    """A session whose drivers are local processes, one for each script given."""

    def __init__(self, *scripts: str) -> None:
        super().__init__("no-docker", Path("."), "no-image", network=False)
        self._scripts = list(scripts)

    def _launch_driver(self) -> subprocess.Popen[bytes]:
        script = self._scripts.pop(0)
        return self._stack.enter_context(
            subprocess.Popen(
                # Not sys.executable: in a virtual environment on Windows that is a
                # launcher, which keeps the pipes open after the script closes them.
                [getattr(sys, "_base_executable", sys.executable), "-c", script],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
            )
        )


@pytest.fixture
def make_session() -> Iterator[Callable[..., LocalSession]]:
    sessions: list[LocalSession] = []

    def make(*scripts: str) -> LocalSession:
        sessions.append(LocalSession(*scripts))
        return sessions[-1]

    yield make
    for session in sessions:
        session.close()


@pytest.mark.parametrize(
    ("reply", "why"),
    [
        ("'not json'", "sent a bad line: 'not json'"),
        ('\'{"type": "ready"}\'', "sent 'ready', not 'done'"),
        ("'[' * 200_000 + ']' * 200_000", "sent a bad line"),
        (f"'x' * {TEN_MB + 10}", "sent a line over 10 MB"),
    ],
    ids=["not json", "not done", "deeply nested", "too long"],
)
def test_a_bad_reply_restarts_the_session_and_the_next_block_works(
    make_session, reply: str, why: str
):
    session = make_session(after_the_block(reply), ANSWERS_EVERY_BLOCK)

    failed = session.run("python", "x = 1", TIMEOUT, no_search)

    assert failed.stdout == failed.stderr == ""
    assert failed.exception is not None
    assert why in failed.exception
    assert failed.exception.endswith(RESTARTED)
    assert session.run("python", "x = 1", TIMEOUT, no_search) == CodeResult(
        "ok", "", None, None
    )


def test_a_driver_that_ends_while_the_code_runs_restarts_the_session(make_session):
    session = make_session(READY + "sys.stdin.readline()\n", ANSWERS_EVERY_BLOCK)

    failed = session.run("python", "x = 1", TIMEOUT, no_search)

    assert failed.exception is not None
    assert "ended while the code was running (it may have run out of memory" in (
        failed.exception
    )
    assert failed.exception.endswith(RESTARTED)
    assert session.run("python", "x = 1", TIMEOUT, no_search).stdout == "ok"


def test_a_python_block_that_runs_over_its_limit_restarts_the_session(make_session):
    session = make_session(SAYS_NOTHING, ANSWERS_EVERY_BLOCK)
    started = time.monotonic()

    failed = session.run("python", "while True: pass", 1, no_search)

    assert failed.exception == f"timed out after 1s. {RESTARTED}"
    assert 1 <= time.monotonic() - started < 5
    assert session.run("python", "x = 1", TIMEOUT, no_search).stdout == "ok"


def test_the_other_languages_get_a_grace_time_to_stop_themselves(
    make_session, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setattr(session_module, "DRIVER_GRACE_SECONDS", 1)
    session = make_session(SAYS_NOTHING)
    started = time.monotonic()

    failed = session.run("bash", "sleep 60", 1, no_search)

    assert failed.exception == f"timed out after 1s. {RESTARTED}"
    assert time.monotonic() - started >= 2


def test_a_driver_that_has_stopped_reading_restarts_the_session_and_can_be_closed(
    make_session,
):
    answers_then_closes_its_input = (
        READY + f"sys.stdin.readline()\nos.close(0)\nprint({DONE!r}, flush=True)\n"
        "time.sleep(60)\n"
    ).replace("import sys, time", "import os, sys, time")
    session = make_session(answers_then_closes_its_input, ANSWERS_EVERY_BLOCK)
    assert session.run("python", "x = 1", TIMEOUT, no_search).stdout == "ok"

    failed = session.run("python", "x = 2", TIMEOUT, no_search)

    assert failed.exception is not None
    assert failed.exception.endswith(RESTARTED)
    assert session.run("python", "x = 3", TIMEOUT, no_search).stdout == "ok"


def test_a_driver_that_does_not_start_is_still_a_start_error(make_session):
    session = make_session("pass")

    with pytest.raises(SandboxStartError, match="did not start"):
        session.run("python", "x = 1", TIMEOUT, no_search)


# A driver that is sent a block, searches for "cats", and ends the block with
# the reply it was sent as its output.
SEARCH = '{"type": "search", "query": "cats", "max_results": 3}'
SEARCHES_THEN_ANSWERS = (
    READY
    + "import json\n"
    + "sys.stdin.readline()\n"
    + f"print({SEARCH!r}, flush=True)\n"
    + "reply = sys.stdin.readline()\n"
    + "print(json.dumps({'type': 'done', 'stdout': reply, 'stderr': '',\n"
    + "                  'exception': None, 'final': None}), flush=True)\n"
    + "time.sleep(60)\n"
)


class Searches:
    """A search that records its calls, takes some time, and gives one reply."""

    def __init__(self, reply: SearchReply, seconds: float = 0) -> None:
        self.reply = reply
        self.seconds = seconds
        self.calls: list[tuple[str, int]] = []

    def __call__(self, query: str, max_results: int) -> SearchReply:
        self.calls.append((query, max_results))
        time.sleep(self.seconds)
        return self.reply


def test_a_search_from_the_code_is_answered_and_the_block_goes_on(make_session):
    session = make_session(SEARCHES_THEN_ANSWERS)
    page = {"title": "T", "url": "https://t.test", "content": "c"}
    search = Searches(SearchReply([page]))

    result = session.run("python", "x = 1", TIMEOUT, search)

    assert search.calls == [("cats", 3)]
    assert json.loads(result.stdout) == {"results": [page], "error": None}


def test_a_failed_search_sends_its_error_to_the_code(make_session):
    session = make_session(SEARCHES_THEN_ANSWERS)
    search = Searches(SearchReply([], "web search failed (BadRequestError): no"))

    result = session.run("python", "x = 1", TIMEOUT, search)

    assert json.loads(result.stdout) == {
        "results": [],
        "error": "web search failed (BadRequestError): no",
    }


def test_time_spent_searching_does_not_count_towards_the_limit(make_session):
    session = make_session(SEARCHES_THEN_ANSWERS)
    search = Searches(SearchReply([]), seconds=2)

    result = session.run("python", "x = 1", 1, search)

    assert result.exception is None


def test_the_limit_still_applies_to_the_time_after_the_search(make_session):
    after_search = SEARCHES_THEN_ANSWERS.replace(
        "reply = sys.stdin.readline()\n",
        "reply = sys.stdin.readline()\ntime.sleep(60)\n",
    )
    session = make_session(after_search)
    started = time.monotonic()

    failed = session.run("python", "x = 1", 1, Searches(SearchReply([]), seconds=1))

    assert failed.exception == f"timed out after 1s. {RESTARTED}"
    assert 2 <= time.monotonic() - started < 6


def test_a_driver_that_never_reads_the_reply_cannot_keep_the_block_running(
    make_session,
):
    driver = (
        READY + f"sys.stdin.readline()\nprint({SEARCH!r}, flush=True)\ntime.sleep(60)\n"
    )
    session = make_session(driver, ANSWERS_EVERY_BLOCK)
    big = SearchReply([{"title": "t", "url": "u", "content": "x" * 20_000_000}])
    started = time.monotonic()

    failed = session.run("python", "x = 1", 2, Searches(big))

    assert failed.exception == f"timed out after 2s. {RESTARTED}"
    assert time.monotonic() - started < 15
    assert session.run("python", "x = 1", TIMEOUT, no_search).stdout == "ok"


def test_a_block_that_a_driver_never_reads_is_a_time_out_and_not_a_hang(make_session):
    session = make_session(SAYS_NOTHING, ANSWERS_EVERY_BLOCK)
    started = time.monotonic()

    failed = session.run("python", "x" * 20_000_000, 2, no_search)

    assert failed.exception == f"timed out after 2s. {RESTARTED}"
    assert time.monotonic() - started < 15
    assert session.run("python", "x = 1", TIMEOUT, no_search).stdout == "ok"


@pytest.mark.parametrize(
    "line",
    [
        '{"type": "search", "query": "cats", "max_results": "3"}',
        '{"type": "search", "query": "cats"}',
    ],
)
def test_a_search_message_of_the_wrong_shape_restarts_the_session(make_session, line):
    session = make_session(after_the_block(repr(line)), ANSWERS_EVERY_BLOCK)

    failed = session.run("python", "x = 1", TIMEOUT, no_search)

    assert failed.exception is not None
    assert "sent a bad line" in failed.exception
    assert failed.exception.endswith(RESTARTED)
    assert session.run("python", "x = 1", TIMEOUT, no_search).stdout == "ok"


def test_a_search_that_raises_is_not_caught(make_session):
    session = make_session(SEARCHES_THEN_ANSWERS)

    def rejected(query: str, max_results: int) -> SearchReply:
        raise PermissionError("the key was rejected")

    with pytest.raises(PermissionError, match="rejected"):
        session.run("python", "x = 1", TIMEOUT, rejected)


# --- the container ---


@pytest.fixture
def session(tmp_path: Path) -> Iterator[DockerCodeSession]:
    with docker_code_session(tmp_path, IMAGE, network=False) as running:
        yield running


@pytest.mark.docker
def test_variables_are_kept_between_blocks(session: DockerCodeSession):
    session.run("python", "x = 5", TIMEOUT, no_search)

    assert session.run("python", "print(x)", TIMEOUT, no_search) == CodeResult(
        "5\n", "", None, None
    )


@pytest.mark.docker
def test_a_variable_survives_an_error(session: DockerCodeSession):
    session.run("python", "x = 5", TIMEOUT, no_search)
    failed = session.run("python", "1 / 0", TIMEOUT, no_search)

    assert failed.exception is not None
    assert "ZeroDivisionError" in failed.exception
    assert session.run("python", "print(x)", TIMEOUT, no_search).stdout == "5\n"


@pytest.mark.docker
def test_a_traceback_shows_the_code_and_not_the_drivers_own_frames(
    session: DockerCodeSession,
):
    result = session.run(
        "python", "def f():\n    return 1 / 0\nf()", TIMEOUT, no_search
    )

    assert result.exception is not None
    assert 'File "<code>", line 3, in <module>' in result.exception
    assert 'File "<code>", line 2, in f' in result.exception
    assert "driver" not in result.exception
    assert "exec(" not in result.exception


@pytest.mark.docker
def test_a_syntax_error_is_reported(session: DockerCodeSession):
    result = session.run("python", "print(", TIMEOUT, no_search)

    assert result.exception is not None
    assert "SyntaxError" in result.exception


@pytest.mark.docker
def test_stderr_is_kept_apart_from_stdout(session: DockerCodeSession):
    code = "import sys\nprint('out')\nprint('err', file=sys.stderr)"

    assert session.run("python", code, TIMEOUT, no_search) == CodeResult(
        "out\n", "err\n", None, None
    )


@pytest.mark.docker
def test_output_of_a_child_program_is_captured(session: DockerCodeSession):
    code = "import subprocess\nsubprocess.run(['echo', 'from child'])"

    assert session.run("python", code, TIMEOUT, no_search).stdout == "from child\n"


@pytest.mark.docker
def test_code_starts_in_the_workspace_and_its_files_are_shared(
    tmp_path: Path, session: DockerCodeSession
):
    session.run(
        "python",
        "import os\nprint(os.getcwd())\nopen('made.txt', 'w').write('hi')",
        TIMEOUT,
        no_search,
    )

    assert (tmp_path / "made.txt").read_text() == "hi"
    assert (
        session.run(
            "python", "import os; print(os.getcwd())", TIMEOUT, no_search
        ).stdout
        == "/workspace\n"
    )


@pytest.mark.docker
def test_reading_input_gives_end_of_file_and_the_session_goes_on(
    session: DockerCodeSession,
):
    result = session.run("python", "input()", TIMEOUT, no_search)

    assert result.exception is not None
    assert "EOFError" in result.exception
    assert (
        session.run("python", "print('alive')", TIMEOUT, no_search).stdout == "alive\n"
    )


@pytest.mark.docker
def test_exit_does_not_end_the_session(session: DockerCodeSession):
    session.run("python", "x = 1", TIMEOUT, no_search)

    result = session.run("python", "exit()", TIMEOUT, no_search)

    assert result.exception is not None
    assert "SystemExit" in result.exception
    assert session.run("python", "print(x)", TIMEOUT, no_search).stdout == "1\n"


@pytest.mark.docker
def test_the_code_cannot_reach_the_drivers_variables(session: DockerCodeSession):
    result = session.run("python", "print('link_out' in globals())", TIMEOUT, no_search)

    assert result.stdout == "False\n"


@pytest.mark.docker
def test_a_lone_surrogate_in_an_exception_message_comes_back(
    session: DockerCodeSession,
):
    result = session.run("python", "raise ValueError(chr(0xD800))", TIMEOUT, no_search)

    assert result.exception is not None
    assert "ValueError" in result.exception
    assert session.run("python", "print('next')", TIMEOUT, no_search).stdout == "next\n"


@pytest.mark.docker
def test_a_lone_surrogate_can_be_printed(session: DockerCodeSession):
    result = session.run("python", "print('a' + chr(0xD800))", TIMEOUT, no_search)

    assert result.exception is None
    assert result.stdout.startswith("a")


@pytest.mark.docker
def test_long_output_keeps_its_head_and_tail(session: DockerCodeSession):
    result = session.run(
        "python", "print('H' + 'a' * 500_000 + 'T')", TIMEOUT, no_search
    )

    assert 200_000 <= len(result.stdout) < 201_000
    assert result.stdout.startswith("Haaa")
    assert result.stdout.endswith("aaT\n")
    assert "characters cut" in result.stdout


@pytest.mark.docker
def test_output_that_fills_the_disk_does_not_leak_into_the_next_block(
    session: DockerCodeSession,
):
    session.run("python", "x = 5", TIMEOUT, no_search)

    # Many small writes, so that some text is still in Python's buffer at the end.
    full = session.run(
        "python", "for _ in range(2_000_000):\n    print('a' * 9)", TIMEOUT, no_search
    )
    after = session.run("python", "print('next', x)", TIMEOUT, no_search)

    assert full.exception is not None
    assert len(full.stdout) <= TEN_MB
    assert after == CodeResult("next 5\n", "", None, None)  # no leftovers, no noise


@pytest.mark.docker
def test_another_language_names_the_available_ones(session: DockerCodeSession):
    result = session.run("ruby", "puts 1", TIMEOUT, no_search)

    assert result.exception is not None
    assert "'ruby'" in result.exception
    assert "python" in result.exception


@pytest.mark.docker
def test_there_is_no_network(session: DockerCodeSession):
    code = "import socket\nsocket.create_connection(('1.1.1.1', 53), timeout=3)"

    result = session.run("python", code, TIMEOUT, no_search)

    assert result.exception is not None
    assert "OSError" in result.exception


@pytest.mark.docker
def test_annotations_in_the_code_are_not_turned_into_strings(
    session: DockerCodeSession,
):
    result = session.run(
        "python", "def f(x: int): pass\nprint(f.__annotations__)", TIMEOUT, no_search
    )

    assert result.stdout == "{'x': <class 'int'>}\n"


@pytest.mark.docker
def test_type_hints_find_a_class_defined_in_the_code(session: DockerCodeSession):
    code = """\
import typing
from dataclasses import dataclass

class A: pass

@dataclass
class B:
    a: A

print(typing.get_type_hints(B)['a'].__name__)
"""

    assert session.run("python", code, TIMEOUT, no_search) == CodeResult(
        "A\n", "", None, None
    )


@pytest.mark.docker
def test_a_function_defined_in_the_code_can_run_in_a_pool(session: DockerCodeSession):
    code = """\
from multiprocessing import Pool

def double(x):
    return x * 2

with Pool(2) as pool:
    print(pool.map(double, [1, 2]))
"""

    assert session.run("python", code, TIMEOUT, no_search) == CodeResult(
        "[2, 4]\n", "", None, None
    )


@pytest.mark.docker
@pytest.mark.parametrize(
    "damage",
    [
        "sys.stdout.close()",
        "sys.stdout = None",
        "sys.stdout = io.StringIO()",
        "sys.stderr = None",
        "os.remove('/output/stdout')",
    ],
)
def test_damaging_the_output_streams_only_affects_that_block(
    damage: str, session: DockerCodeSession
):
    session.run("python", "x = 1", TIMEOUT, no_search)

    session.run(
        "python", f"import io, os, sys\n{damage}\nprint('lost')", TIMEOUT, no_search
    )

    assert session.run("python", "print('fine', x)", TIMEOUT, no_search) == CodeResult(
        "fine 1\n", "", None, None
    )


@pytest.mark.docker
@pytest.mark.parametrize("name", ["stdout", "stderr"])
def test_putting_back_the_original_stream_still_shows_the_output(
    name: str, session: DockerCodeSession
):
    code = f"""\
import io, sys
sys.{name} = io.StringIO()
sys.{name} = sys.__{name}__
print('visible', file=sys.{name})
"""

    result = session.run("python", code, TIMEOUT, no_search)
    later = session.run("python", "print('later')", TIMEOUT, no_search)

    assert (result.stdout, result.stderr)[name == "stderr"] == "visible\n"
    assert later == CodeResult("later\n", "", None, None)


@pytest.mark.docker
def test_lines_printed_by_several_threads_arrive_whole(session: DockerCodeSession):
    code = """\
import threading

def work(i):
    for j in range(200):
        print('line', i, j)

threads = [threading.Thread(target=work, args=(i,)) for i in range(8)]
for thread in threads:
    thread.start()
for thread in threads:
    thread.join()
"""

    lines = session.run("python", code, TIMEOUT, no_search).stdout.splitlines()

    torn = [line for line in lines if not re.fullmatch(r"line \d \d+", line)]
    assert len(lines) >= 1600
    assert (
        len(torn) < len(lines) / 100
    )  # print is two writes, so a rare mix is possible


@pytest.mark.docker
def test_a_workspace_file_named_like_a_standard_module_does_not_stop_the_start(
    tmp_path: Path, session: DockerCodeSession
):
    (tmp_path / "json.py").write_text("raise RuntimeError('shadowed')")
    (tmp_path / "queue.py").write_text("raise RuntimeError('shadowed')")

    assert session.run("python", "print(1)", TIMEOUT, no_search) == CodeResult(
        "1\n", "", None, None
    )


@pytest.mark.docker
def test_the_code_can_import_modules_from_the_workspace(
    tmp_path: Path, session: DockerCodeSession
):
    (tmp_path / "helper.py").write_text("VALUE = 7")

    assert (
        session.run(
            "python", "import helper\nprint(helper.VALUE)", TIMEOUT, no_search
        ).stdout
        == "7\n"
    )


@pytest.mark.docker
def test_a_child_made_by_fork_does_not_go_on_serving_the_link(
    session: DockerCodeSession,
):
    session.run("python", "import os\nos.fork()\nprint('forked')", TIMEOUT, no_search)

    assert session.run("python", "print('one')", TIMEOUT, no_search) == CodeResult(
        "one\n", "", None, None
    )
    assert session.run("python", "print('two')", TIMEOUT, no_search) == CodeResult(
        "two\n", "", None, None
    )


@pytest.mark.docker
def test_a_session_that_dies_is_a_message_and_the_next_block_works(
    session: DockerCodeSession,
):
    result = session.run(
        "python", "import os\nos.kill(os.getpid(), 9)", TIMEOUT, no_search
    )

    assert result.exception is not None
    assert "code session ended while the code was running" in result.exception
    assert RESTARTED in result.exception
    assert session.run("python", "print('new')", TIMEOUT, no_search).stdout == "new\n"


def container_exists(short_id: str) -> bool:
    listed = subprocess.run(
        ["docker", "ps", "-a", "--quiet", "--filter", f"id={short_id}"],
        capture_output=True,
        text=True,
        check=True,
    )
    return bool(listed.stdout.strip())


@pytest.mark.docker
def test_ctrl_c_stops_the_wait_for_a_long_block(session: DockerCodeSession):
    session.run("python", "pass", TIMEOUT, no_search)
    key_press = threading.Timer(0.5, _thread.interrupt_main)
    started = time.monotonic()

    key_press.start()
    with pytest.raises(KeyboardInterrupt):
        session.run("python", "import time\ntime.sleep(30)", TIMEOUT, no_search)

    assert time.monotonic() - started < 5


@pytest.mark.docker
def test_ctrl_c_stops_the_wait_for_code_that_never_ends(session: DockerCodeSession):
    session.run("python", "pass", TIMEOUT, no_search)
    key_press = threading.Timer(0.5, _thread.interrupt_main)
    started = time.monotonic()

    key_press.start()
    with pytest.raises(KeyboardInterrupt):
        session.run("bash", "while true; do :; done", TIMEOUT, no_search)

    assert time.monotonic() - started < 5


@pytest.mark.docker
def test_the_container_is_removed_on_exit(tmp_path: Path):
    with docker_code_session(tmp_path, IMAGE, network=False) as session:
        # The container's hostname is its short id.
        short_id = session.run(
            "python", "import socket; print(socket.gethostname())", TIMEOUT, no_search
        )
        assert container_exists(short_id.stdout.strip())

    assert not container_exists(short_id.stdout.strip())


@pytest.mark.docker
def test_nothing_starts_until_the_first_block(tmp_path: Path):
    with docker_code_session(tmp_path, "no-such-image:0", network=False):
        pass


@pytest.mark.docker
def test_an_image_without_python_is_a_clear_start_error(tmp_path: Path):
    with (
        docker_code_session(tmp_path, IMAGE_WITHOUT_PYTHON, network=False) as session,
        pytest.raises(SandboxStartError, match="python3"),
    ):
        session.run("python", "print(1)", TIMEOUT, no_search)


# --- FINAL ---


@pytest.mark.docker
def test_final_gives_the_value_as_text(session: DockerCodeSession):
    result = session.run("python", 'FINAL({"a": 1})', TIMEOUT, no_search)

    assert result == CodeResult("", "", None, "{'a': 1}")


@pytest.mark.docker
def test_a_block_that_does_not_call_final_has_no_final(session: DockerCodeSession):
    assert session.run("python", "print(1)", TIMEOUT, no_search).final is None


@pytest.mark.docker
def test_final_without_a_value_is_an_empty_answer(session: DockerCodeSession):
    assert session.run("python", "FINAL()", TIMEOUT, no_search).final == ""


@pytest.mark.docker
def test_except_exception_does_not_catch_final(session: DockerCodeSession):
    code = "try:\n    FINAL('done')\nexcept Exception:\n    print('caught')"

    assert session.run("python", code, TIMEOUT, no_search) == CodeResult(
        "", "", None, "done"
    )


@pytest.mark.docker
def test_code_after_final_does_not_run_and_what_came_before_is_kept(
    session: DockerCodeSession,
):
    result = session.run(
        "python", "print('table')\nFINAL('answer')\nprint('after')", TIMEOUT, no_search
    )

    assert result == CodeResult("table\n", "", None, "answer")


@pytest.mark.docker
def test_variables_survive_final_and_final_stays_available(
    session: DockerCodeSession,
):
    session.run("python", "x = 5\nFINAL(x)", TIMEOUT, no_search)

    assert session.run("python", "FINAL(x + 1)", TIMEOUT, no_search).final == "6"


@pytest.mark.docker
def test_a_value_that_cannot_be_turned_into_text_is_an_ordinary_error(
    session: DockerCodeSession,
):
    code = """\
class Bad:
    def __str__(self):
        raise ValueError('no text')

FINAL(Bad())
"""

    result = session.run("python", code, TIMEOUT, no_search)

    assert result.final is None
    assert result.exception is not None
    assert "ValueError: no text" in result.exception
    assert session.run("python", "print('next')", TIMEOUT, no_search).stdout == "next\n"


@pytest.mark.docker
def test_a_long_final_keeps_its_head_and_tail(session: DockerCodeSession):
    result = session.run(
        "python", "FINAL('H' + 'a' * 500_000 + 'T')", TIMEOUT, no_search
    )

    assert result.final is not None
    assert 200_000 <= len(result.final) < 201_000
    assert result.final.startswith("Haaa")
    assert result.final.endswith("aaT")
    assert "characters cut" in result.final


@pytest.mark.docker
def test_final_takes_its_value_by_the_name_answer(session: DockerCodeSession):
    assert session.run("python", "FINAL(answer=42)", TIMEOUT, no_search).final == "42"


# --- bash, awk and time limits ---

LIST_PROCESSES = """\
import os
for pid in filter(str.isdigit, os.listdir('/proc')):
    try:
        print(open(f'/proc/{pid}/cmdline').read().replace(chr(0), ' '))
    except OSError:
        pass
"""


@pytest.mark.docker
def test_bash_output_is_captured_and_the_code_is_not_part_of_it(
    session: DockerCodeSession,
):
    assert session.run(
        "bash", "echo out; echo err >&2", TIMEOUT, no_search
    ) == CodeResult("out\n", "err\n", None, None)
    assert session.run("bash", "true", TIMEOUT, no_search) == CodeResult(
        "", "", None, None
    )


@pytest.mark.docker
def test_a_bash_exit_code_is_reported_and_python_is_not_touched(
    session: DockerCodeSession,
):
    session.run("python", "x = 5", TIMEOUT, no_search)

    failed = session.run("bash", "echo before; exit 2", TIMEOUT, no_search)

    assert failed == CodeResult("before\n", "", "exit code 2", None)
    assert session.run("python", "print(x)", TIMEOUT, no_search).stdout == "5\n"


@pytest.mark.docker
def test_bash_starts_fresh_each_time_but_files_stay(session: DockerCodeSession):
    session.run("bash", "X=5; echo data > kept.txt", TIMEOUT, no_search)

    result = session.run("bash", 'echo "[$X]"; cat kept.txt', TIMEOUT, no_search)

    assert result.stdout == "[]\ndata\n"


@pytest.mark.docker
@pytest.mark.parametrize("language", ["bash", "awk"])
def test_code_longer_than_one_argument_can_hold_is_run(
    language: str, session: DockerCodeSession
):
    code = (
        "# "
        + "x" * 300_000
        + ("\necho fine" if language == "bash" else '\nBEGIN { print "fine" }')
    )

    assert session.run(language, code, TIMEOUT, no_search) == CodeResult(
        "fine\n", "", None, None
    )


@pytest.mark.docker
def test_background_jobs_of_a_bash_block_are_stopped_when_it_ends(
    session: DockerCodeSession,
):
    session.run("bash", "sleep 301 &\nsleep 302 &\necho started", TIMEOUT, no_search)

    processes = session.run("python", LIST_PROCESSES, TIMEOUT, no_search).stdout

    assert "sleep 301" not in processes
    assert "sleep 302" not in processes


@pytest.mark.docker
def test_awk_reads_the_file_named_in_its_input_line(
    tmp_path: Path, session: DockerCodeSession
):
    (tmp_path / "access.log").write_text("a 1\nb 2\n")

    result = session.run(
        "awk",
        "# input: access.log\n{ total += $2 } END { print total }",
        TIMEOUT,
        no_search,
    )

    assert result == CodeResult("3\n", "", None, None)


@pytest.mark.docker
@pytest.mark.parametrize("name", ["a=b.txt", "x=1", "-v.txt"])
def test_awk_reads_an_input_file_whose_name_awk_could_take_for_something_else(
    name: str, tmp_path: Path, session: DockerCodeSession
):
    (tmp_path / name).write_text("a 1\nb 2\n")

    result = session.run(
        "awk",
        f"# input: {name}\n{{ total += $2 }} END {{ print total }}",
        TIMEOUT,
        no_search,
    )

    assert result == CodeResult("3\n", "", None, None)


@pytest.mark.docker
def test_awk_reads_an_input_file_given_by_its_full_path(
    tmp_path: Path, session: DockerCodeSession
):
    (tmp_path / "a=b.txt").write_text("a 1\nb 2\n")

    result = session.run(
        "awk",
        "# input: /workspace/a=b.txt\n{ total += $2 } END { print total }",
        TIMEOUT,
        no_search,
    )

    assert result == CodeResult("3\n", "", None, None)


@pytest.mark.docker
def test_awk_without_an_input_line_gets_no_file_and_does_not_wait_for_input(
    session: DockerCodeSession,
):
    assert (
        session.run("awk", 'BEGIN { print "hi" }', TIMEOUT, no_search).stdout == "hi\n"
    )
    assert (
        session.run("awk", "{ print } END { print NR }", TIMEOUT, no_search).stdout
        == "0\n"
    )


@pytest.mark.docker
def test_awk_with_a_missing_input_file_reports_its_exit_code(
    session: DockerCodeSession,
):
    result = session.run("awk", "# input: nothing.txt\n{ print }", TIMEOUT, no_search)

    assert result.exception == "exit code 2"
    assert "nothing.txt" in result.stderr


@pytest.mark.docker
def test_an_unknown_language_lists_the_three_available(session: DockerCodeSession):
    result = session.run("ruby", "puts 1", TIMEOUT, no_search)

    assert result.exception is not None
    assert "python, bash, awk" in result.exception


@pytest.mark.docker
def test_a_bash_block_over_its_limit_is_stopped_and_python_keeps_its_variables(
    session: DockerCodeSession,
):
    session.run("python", "x = 5", TIMEOUT, no_search)
    started = time.monotonic()

    result = session.run("bash", "sleep 301 &\nsleep 60", 2, no_search)

    assert result == CodeResult("", "", "timed out after 2s", None)
    assert time.monotonic() - started < 15
    assert session.run("python", "print(x)", TIMEOUT, no_search).stdout == "5\n"
    assert (
        "sleep 301"
        not in session.run("python", LIST_PROCESSES, TIMEOUT, no_search).stdout
    )


@pytest.mark.docker
def test_a_python_block_over_its_limit_restarts_the_session_and_says_so(
    session: DockerCodeSession,
):
    session.run("python", "x = 5", TIMEOUT, no_search)
    hostname = session.run(
        "python", "import socket; print(socket.gethostname())", TIMEOUT, no_search
    )

    result = session.run("python", "while True: pass", 2, no_search)

    assert result.exception == f"timed out after 2s. {RESTARTED}"
    assert not container_exists(hostname.stdout.strip())
    after = session.run("python", "print(x)", TIMEOUT, no_search)
    assert after.exception is not None
    assert "NameError" in after.exception


def ends_with_a_message_and_the_next_block_works(
    session: DockerCodeSession, language: str, code: str, timeout: int = TIMEOUT
) -> CodeResult:
    """Run the code, and check that the next block works. Return the code's result."""
    result = session.run(language, code, timeout, no_search)

    assert session.run("python", "print('next')", TIMEOUT, no_search) == CodeResult(
        "next\n", "", None, None
    )
    assert session.run("bash", "echo next", TIMEOUT, no_search).stdout == "next\n"
    return result


@pytest.mark.docker
@pytest.mark.parametrize(
    ("language", "code"),
    [
        ("bash", "kill -9 -1"),
        ("python", "import os\nos.system('kill -9 -1')"),
    ],
)
def test_code_that_kills_every_process_ends_in_a_message(
    language: str, code: str, session: DockerCodeSession
):
    result = ends_with_a_message_and_the_next_block_works(session, language, code)

    assert result.exception is not None
    assert result.exception.endswith(RESTARTED)


@pytest.mark.docker
def test_code_that_uses_up_the_memory_ends_in_a_message(session: DockerCodeSession):
    result = ends_with_a_message_and_the_next_block_works(
        session, "python", "data = bytearray(3 * 1024**3)"
    )

    assert result.exception is not None


@pytest.mark.docker
def test_code_that_never_ends_ends_in_a_message(session: DockerCodeSession):
    result = ends_with_a_message_and_the_next_block_works(
        session, "python", "while True: pass", timeout=2
    )

    assert result.exception == f"timed out after 2s. {RESTARTED}"


@pytest.mark.docker
@pytest.mark.parametrize("fd", [1, 2])
def test_closing_an_output_descriptor_does_not_harm_the_next_block(
    fd: int, session: DockerCodeSession
):
    session.run("python", "x = 1", TIMEOUT, no_search)
    session.run("python", f"with open({fd}, 'w'):\n    pass", TIMEOUT, no_search)

    assert session.run("python", "print(x)", TIMEOUT, no_search) == CodeResult(
        "1\n", "", None, None
    )


@pytest.mark.docker
def test_a_pool_worker_that_calls_final_ends_in_a_message(session: DockerCodeSession):
    code = """\
from multiprocessing import Pool

def work(x):
    FINAL(x)

with Pool(2) as pool:
    pool.map(work, [1, 2])
"""

    result = ends_with_a_message_and_the_next_block_works(
        session, "python", code, timeout=3
    )

    assert result.final is None
    assert result.exception is not None


@pytest.mark.docker
def test_twenty_megabytes_from_bash_are_capped_and_the_session_still_works(
    session: DockerCodeSession,
):
    result = session.run("bash", "yes aaaaaaaaa | head -c 20000000", TIMEOUT, no_search)

    assert len(result.stdout) < 201_000
    assert "characters cut" in result.stdout
    assert session.run("bash", "echo next", TIMEOUT, no_search).stdout == "next\n"
    assert session.run("python", "print('next')", TIMEOUT, no_search).stdout == "next\n"


@pytest.mark.docker
def test_programs_run_through_timeout_are_stopped_when_a_bash_block_ends(
    session: DockerCodeSession,
):
    session.run("bash", "timeout 300 sleep 299 &\necho started", TIMEOUT, no_search)

    assert (
        "sleep 299"
        not in session.run("python", LIST_PROCESSES, TIMEOUT, no_search).stdout
    )


@pytest.mark.docker
def test_programs_that_made_their_own_process_group_are_stopped_at_the_limit(
    session: DockerCodeSession,
):
    loop = "timeout 300 bash -c 'while :; do echo leak; sleep 0.3; done'"

    result = session.run("bash", loop, 2, no_search)

    assert result.exception == "timed out after 2s"
    assert (
        "leak; sleep"
        not in session.run("python", LIST_PROCESSES, TIMEOUT, no_search).stdout
    )
    assert (
        session.run("bash", "sleep 1; echo mine", TIMEOUT, no_search).stdout == "mine\n"
    )


@pytest.mark.docker
def test_a_block_that_cannot_be_written_is_its_own_error_and_the_session_goes_on(
    session: DockerCodeSession,
):
    session.run("python", "x = 5", TIMEOUT, no_search)
    session.run(
        "python",
        "open('/output/big', 'wb').write(bytes(11 * 1024 * 1024))",
        TIMEOUT,
        no_search,
    )

    failed = session.run("bash", "echo hi", TIMEOUT, no_search)

    assert failed.exception is not None
    assert "No space left" in failed.exception
    session.run("python", "import os\nos.remove('/output/big')", TIMEOUT, no_search)
    assert session.run("bash", "echo hi", TIMEOUT, no_search).stdout == "hi\n"
    assert session.run("python", "print(x)", TIMEOUT, no_search).stdout == "5\n"


@pytest.mark.docker
@pytest.mark.parametrize(
    ("language", "code"), [("bash", "pwd"), ("awk", 'BEGIN { system("pwd") }')]
)
def test_bash_and_awk_start_in_the_workspace_wherever_python_has_moved(
    language: str, code: str, session: DockerCodeSession
):
    session.run("python", "import os\nos.chdir('/tmp')", TIMEOUT, no_search)

    assert session.run(language, code, TIMEOUT, no_search).stdout == "/workspace\n"


# --- web_search ---


def echo(query: str, max_results: int) -> SearchReply:
    """A search that answers with one result whose title is the query."""
    page = {"title": query, "url": "https://t.test", "content": str(max_results)}
    return SearchReply([page])


@pytest.mark.docker
def test_web_search_gives_a_list_of_dicts_with_the_default_of_five(
    session: DockerCodeSession,
):
    code = "results = web_search('cats')\nprint(type(results).__name__, results[0])"

    result = session.run("python", code, TIMEOUT, echo)

    assert result.stdout == (
        "list {'title': 'cats', 'url': 'https://t.test', 'content': '5'}\n"
    )


@pytest.mark.docker
def test_web_search_passes_max_results_on(session: DockerCodeSession):
    result = session.run(
        "python", "print(web_search('x', max_results=3)[0]['content'])", TIMEOUT, echo
    )

    assert result.stdout == "3\n"


@pytest.mark.docker
def test_a_failed_search_is_a_search_error_the_code_can_catch(
    session: DockerCodeSession,
):
    code = """\
try:
    web_search('x')
except SearchError as error:
    print('caught', error)
print(issubclass(SearchError, Exception))
"""

    def fails(query: str, max_results: int) -> SearchReply:
        return SearchReply([], "web search failed (TimeoutError): slow")

    result = session.run("python", code, TIMEOUT, fails)

    assert result.stdout == ("caught web search failed (TimeoutError): slow\nTrue\n")
    assert result.exception is None


@pytest.mark.docker
@pytest.mark.parametrize(
    "code",
    [
        "web_search(5)",
        "web_search(None)",
        "web_search('x', '5')",
        "web_search('x', 5.0)",
        "web_search('x', True)",
        "web_search('x', None)",
        "web_search(query=['x'])",
    ],
)
def test_arguments_of_the_wrong_type_are_a_type_error_and_nothing_is_searched(
    code: str, session: DockerCodeSession
):
    result = session.run("python", code, TIMEOUT, no_search)

    assert result.exception is not None
    assert "TypeError" in result.exception


@pytest.mark.docker
def test_web_search_is_defined_next_to_final_and_is_not_a_driver_variable(
    session: DockerCodeSession,
):
    code = "print(web_search.__module__, SearchError.__module__, 'host' in globals())"

    assert session.run("python", code, TIMEOUT, no_search).stdout == (
        "__main__ __main__ False\n"
    )


@pytest.mark.docker
def test_eight_threads_each_get_their_own_answer(session: DockerCodeSession):
    code = """\
import threading

answers = {}

def work(i):
    for j in range(5):
        query = f'thread {i} search {j}'
        answers[query] = web_search(query)[0]['title']

threads = [threading.Thread(target=work, args=(i,)) for i in range(8)]
for thread in threads:
    thread.start()
for thread in threads:
    thread.join()
print(len(answers), all(query == title for query, title in answers.items()))
"""

    def slow_echo(query: str, max_results: int) -> SearchReply:
        time.sleep(0.01)
        return echo(query, max_results)

    assert session.run("python", code, TIMEOUT, slow_echo).stdout == "40 True\n"


@pytest.mark.docker
def test_a_search_from_another_process_is_an_error_and_the_session_goes_on(
    session: DockerCodeSession,
):
    code = """\
from multiprocessing import Pool

def work(query):
    try:
        return web_search(query)
    except SearchError as error:
        return str(error)

with Pool(2) as pool:
    print(pool.map(work, ['a', 'b']))
    try:
        pool.map(web_search, ['c'])
    except SearchError as error:
        print('raised', error)
"""

    result = ends_with_a_message_and_the_next_block_works(
        session, "python", code, timeout=20
    )

    assert result.exception is None
    assert "works from threads, not from other processes" in result.stdout
    assert result.stdout.count("not from other processes") == 3


@pytest.mark.docker
def test_a_thread_left_over_from_an_earlier_block_cannot_disturb_the_next_one(
    session: DockerCodeSession,
):
    # The thread searches while no block is running.
    leave_a_thread = """\
import threading, time

outcome = []

def late():
    time.sleep(1)
    try:
        outcome.append(web_search('late'))
    except SearchError as error:
        outcome.append(str(error))

threading.Thread(target=late).start()
"""
    session.run("python", leave_a_thread, TIMEOUT, no_search)
    time.sleep(2)

    result = session.run("python", "print(outcome)", TIMEOUT, no_search)

    assert "only while a block is running" in result.stdout
    assert session.run("python", "print(web_search('mine'))", TIMEOUT, echo).stdout == (
        "[{'title': 'mine', 'url': 'https://t.test', 'content': '5'}]\n"
    )


@pytest.mark.docker
def test_a_search_still_under_way_when_the_block_ends_is_finished_first(
    session: DockerCodeSession,
):
    start_a_search = """\
import threading, time

outcome = []
thread = threading.Thread(target=lambda: outcome.append(web_search('slow')))
thread.start()
time.sleep(0.3)
"""
    searches = Searches(SearchReply([{"title": "T", "url": "u", "content": "c"}]), 1)

    session.run("python", start_a_search, TIMEOUT, searches)
    result = session.run("python", "thread.join()\nprint(outcome)", TIMEOUT, no_search)

    assert searches.calls == [("slow", 5)]
    assert result.stdout == "[[{'title': 'T', 'url': 'u', 'content': 'c'}]]\n"
    assert session.run("python", "print(1)", TIMEOUT, no_search).stdout == "1\n"


@pytest.mark.docker
def test_a_search_that_raises_ends_the_program_and_the_container_is_still_removed(
    tmp_path: Path,
):
    def rejected(query: str, max_results: int) -> SearchReply:
        raise PermissionError("the key was rejected")

    with (
        pytest.raises(PermissionError, match="rejected"),
        docker_code_session(tmp_path, IMAGE, network=False) as running,
    ):
        short_id = running.run(
            "python", "import socket; print(socket.gethostname())", TIMEOUT, no_search
        )
        running.run("python", "web_search('x')", TIMEOUT, rejected)

    assert not container_exists(short_id.stdout.strip())


@pytest.mark.docker
def test_a_search_cut_short_by_a_signal_does_not_give_the_next_search_its_results(
    session: DockerCodeSession,
):
    code = """\
import signal

def give_up(*args):
    raise TimeoutError('too slow')

signal.signal(signal.SIGALRM, give_up)
signal.alarm(1)
try:
    web_search('FIRST')
except TimeoutError:
    print('interrupted')
print(web_search('SECOND')[0]['title'])
x = 5
"""

    def slow_echo(query: str, max_results: int) -> SearchReply:
        time.sleep(2 if query == "FIRST" else 0)
        return echo(query, max_results)

    result = session.run("python", code, TIMEOUT, slow_echo)

    assert result == CodeResult("interrupted\nSECOND\n", "", None, None)
    assert session.run("python", "print(x)", TIMEOUT, no_search).stdout == "5\n"


@pytest.mark.docker
@pytest.mark.parametrize("ending", ["FINAL('done')", "raise ValueError('stop')"])
def test_searches_still_queued_in_threads_are_not_made_when_the_block_ends(
    ending: str, session: DockerCodeSession
):
    code = f"""\
import threading, time

def work():
    try:
        web_search('queued')
    except SearchError:
        pass

for _ in range(50):
    threading.Thread(target=work).start()
time.sleep(0.3)
{ending}
"""
    searches = Searches(SearchReply([]), seconds=0.5)
    started = time.monotonic()

    session.run("python", code, TIMEOUT, searches)

    assert len(searches.calls) == 1  # only the one under way is finished
    assert time.monotonic() - started < 5
