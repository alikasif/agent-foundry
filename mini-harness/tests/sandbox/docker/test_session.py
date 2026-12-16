import _thread
import re
import subprocess
import sys
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest

from mini_harness.sandbox.base import CodeResult
from mini_harness.sandbox.docker.container import SandboxStartError
from mini_harness.sandbox.docker.session import (
    DRIVER_SOURCE,
    DockerCodeSession,
    Done,
    Link,
    Ready,
    docker_code_session,
)

IMAGE = "python:3.13-slim"
IMAGE_WITHOUT_PYTHON = "debian:bookworm-slim"
WINDOWS_COMMAND_LINE_LIMIT = 20_000  # the real limit is about 32,000
TEN_MB = 10 * 1024 * 1024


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


def test_a_line_over_ten_megabytes_is_an_error():
    script = f"print('x' * {TEN_MB + 10})"
    with fake_driver(script) as link, pytest.raises(RuntimeError, match="10 MB"):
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


def test_a_driver_that_ends_before_it_is_ready_is_a_start_error():
    with (
        fake_driver("pass") as link,
        pytest.raises(SandboxStartError, match="did not start"),
    ):
        link.wait_until_ready()


def test_the_end_of_output_is_none():
    with fake_driver("pass") as link:
        assert link.receive() is None


# --- the container ---


@pytest.fixture
def session(tmp_path: Path) -> Iterator[DockerCodeSession]:
    with docker_code_session(tmp_path, IMAGE, network=False) as running:
        yield running


@pytest.mark.docker
def test_variables_are_kept_between_blocks(session: DockerCodeSession):
    session.run("python", "x = 5")

    assert session.run("python", "print(x)") == CodeResult("5\n", "", None, None)


@pytest.mark.docker
def test_a_variable_survives_an_error(session: DockerCodeSession):
    session.run("python", "x = 5")
    failed = session.run("python", "1 / 0")

    assert failed.exception is not None
    assert "ZeroDivisionError" in failed.exception
    assert session.run("python", "print(x)").stdout == "5\n"


@pytest.mark.docker
def test_a_traceback_shows_the_code_and_not_the_drivers_own_frames(
    session: DockerCodeSession,
):
    result = session.run("python", "def f():\n    return 1 / 0\nf()")

    assert result.exception is not None
    assert 'File "<code>", line 3, in <module>' in result.exception
    assert 'File "<code>", line 2, in f' in result.exception
    assert "driver" not in result.exception
    assert "exec(" not in result.exception


@pytest.mark.docker
def test_a_syntax_error_is_reported(session: DockerCodeSession):
    result = session.run("python", "print(")

    assert result.exception is not None
    assert "SyntaxError" in result.exception


@pytest.mark.docker
def test_stderr_is_kept_apart_from_stdout(session: DockerCodeSession):
    code = "import sys\nprint('out')\nprint('err', file=sys.stderr)"

    assert session.run("python", code) == CodeResult("out\n", "err\n", None, None)


@pytest.mark.docker
def test_output_of_a_child_program_is_captured(session: DockerCodeSession):
    code = "import subprocess\nsubprocess.run(['echo', 'from child'])"

    assert session.run("python", code).stdout == "from child\n"


@pytest.mark.docker
def test_code_starts_in_the_workspace_and_its_files_are_shared(
    tmp_path: Path, session: DockerCodeSession
):
    session.run(
        "python", "import os\nprint(os.getcwd())\nopen('made.txt', 'w').write('hi')"
    )

    assert (tmp_path / "made.txt").read_text() == "hi"
    assert (
        session.run("python", "import os; print(os.getcwd())").stdout == "/workspace\n"
    )


@pytest.mark.docker
def test_reading_input_gives_end_of_file_and_the_session_goes_on(
    session: DockerCodeSession,
):
    result = session.run("python", "input()")

    assert result.exception is not None
    assert "EOFError" in result.exception
    assert session.run("python", "print('alive')").stdout == "alive\n"


@pytest.mark.docker
def test_exit_does_not_end_the_session(session: DockerCodeSession):
    session.run("python", "x = 1")

    result = session.run("python", "exit()")

    assert result.exception is not None
    assert "SystemExit" in result.exception
    assert session.run("python", "print(x)").stdout == "1\n"


@pytest.mark.docker
def test_the_code_cannot_reach_the_drivers_variables(session: DockerCodeSession):
    result = session.run("python", "print('link_out' in globals())")

    assert result.stdout == "False\n"


@pytest.mark.docker
def test_a_lone_surrogate_in_an_exception_message_comes_back(
    session: DockerCodeSession,
):
    result = session.run("python", "raise ValueError(chr(0xD800))")

    assert result.exception is not None
    assert "ValueError" in result.exception
    assert session.run("python", "print('next')").stdout == "next\n"


@pytest.mark.docker
def test_a_lone_surrogate_can_be_printed(session: DockerCodeSession):
    result = session.run("python", "print('a' + chr(0xD800))")

    assert result.exception is None
    assert result.stdout.startswith("a")


@pytest.mark.docker
def test_long_output_keeps_its_head_and_tail(session: DockerCodeSession):
    result = session.run("python", "print('H' + 'a' * 500_000 + 'T')")

    assert 200_000 <= len(result.stdout) < 201_000
    assert result.stdout.startswith("Haaa")
    assert result.stdout.endswith("aaT\n")
    assert "characters cut" in result.stdout


@pytest.mark.docker
def test_output_that_fills_the_disk_does_not_leak_into_the_next_block(
    session: DockerCodeSession,
):
    session.run("python", "x = 5")

    # Many small writes, so that some text is still in Python's buffer at the end.
    full = session.run("python", "for _ in range(2_000_000):\n    print('a' * 9)")
    after = session.run("python", "print('next', x)")

    assert full.exception is not None
    assert len(full.stdout) <= TEN_MB
    assert after == CodeResult("next 5\n", "", None, None)  # no leftovers, no noise


@pytest.mark.docker
def test_another_language_names_the_available_ones(session: DockerCodeSession):
    result = session.run("ruby", "puts 1")

    assert result.exception is not None
    assert "'ruby'" in result.exception
    assert "python" in result.exception


@pytest.mark.docker
def test_there_is_no_network(session: DockerCodeSession):
    code = "import socket\nsocket.create_connection(('1.1.1.1', 53), timeout=3)"

    result = session.run("python", code)

    assert result.exception is not None
    assert "OSError" in result.exception


@pytest.mark.docker
def test_annotations_in_the_code_are_not_turned_into_strings(
    session: DockerCodeSession,
):
    result = session.run("python", "def f(x: int): pass\nprint(f.__annotations__)")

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

    assert session.run("python", code) == CodeResult("A\n", "", None, None)


@pytest.mark.docker
def test_a_function_defined_in_the_code_can_run_in_a_pool(session: DockerCodeSession):
    code = """\
from multiprocessing import Pool

def double(x):
    return x * 2

with Pool(2) as pool:
    print(pool.map(double, [1, 2]))
"""

    assert session.run("python", code) == CodeResult("[2, 4]\n", "", None, None)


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
    session.run("python", "x = 1")

    session.run("python", f"import io, os, sys\n{damage}\nprint('lost')")

    assert session.run("python", "print('fine', x)") == CodeResult(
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

    result = session.run("python", code)
    later = session.run("python", "print('later')")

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

    lines = session.run("python", code).stdout.splitlines()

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

    assert session.run("python", "print(1)") == CodeResult("1\n", "", None, None)


@pytest.mark.docker
def test_the_code_can_import_modules_from_the_workspace(
    tmp_path: Path, session: DockerCodeSession
):
    (tmp_path / "helper.py").write_text("VALUE = 7")

    assert session.run("python", "import helper\nprint(helper.VALUE)").stdout == "7\n"


@pytest.mark.docker
def test_a_child_made_by_fork_does_not_go_on_serving_the_link(
    session: DockerCodeSession,
):
    session.run("python", "import os\nos.fork()\nprint('forked')")

    assert session.run("python", "print('one')") == CodeResult("one\n", "", None, None)
    assert session.run("python", "print('two')") == CodeResult("two\n", "", None, None)


@pytest.mark.docker
def test_a_session_that_dies_is_an_error_naming_it(session: DockerCodeSession):
    with pytest.raises(RuntimeError, match="code session"):
        session.run("python", "import os\nos.kill(os.getpid(), 9)")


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
    session.run("python", "pass")
    key_press = threading.Timer(0.5, _thread.interrupt_main)
    started = time.monotonic()

    key_press.start()
    with pytest.raises(KeyboardInterrupt):
        session.run("python", "import time\ntime.sleep(30)")

    assert time.monotonic() - started < 5


@pytest.mark.docker
def test_the_container_is_removed_on_exit(tmp_path: Path):
    with docker_code_session(tmp_path, IMAGE, network=False) as session:
        # The container's hostname is its short id.
        short_id = session.run("python", "import socket; print(socket.gethostname())")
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
        session.run("python", "print(1)")


# --- FINAL ---


@pytest.mark.docker
def test_final_gives_the_value_as_text(session: DockerCodeSession):
    result = session.run("python", 'FINAL({"a": 1})')

    assert result == CodeResult("", "", None, "{'a': 1}")


@pytest.mark.docker
def test_a_block_that_does_not_call_final_has_no_final(session: DockerCodeSession):
    assert session.run("python", "print(1)").final is None


@pytest.mark.docker
def test_final_without_a_value_is_an_empty_answer(session: DockerCodeSession):
    assert session.run("python", "FINAL()").final == ""


@pytest.mark.docker
def test_except_exception_does_not_catch_final(session: DockerCodeSession):
    code = "try:\n    FINAL('done')\nexcept Exception:\n    print('caught')"

    assert session.run("python", code) == CodeResult("", "", None, "done")


@pytest.mark.docker
def test_code_after_final_does_not_run_and_what_came_before_is_kept(
    session: DockerCodeSession,
):
    result = session.run("python", "print('table')\nFINAL('answer')\nprint('after')")

    assert result == CodeResult("table\n", "", None, "answer")


@pytest.mark.docker
def test_variables_survive_final_and_final_stays_available(
    session: DockerCodeSession,
):
    session.run("python", "x = 5\nFINAL(x)")

    assert session.run("python", "FINAL(x + 1)").final == "6"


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

    result = session.run("python", code)

    assert result.final is None
    assert result.exception is not None
    assert "ValueError: no text" in result.exception
    assert session.run("python", "print('next')").stdout == "next\n"


@pytest.mark.docker
def test_a_long_final_keeps_its_head_and_tail(session: DockerCodeSession):
    result = session.run("python", "FINAL('H' + 'a' * 500_000 + 'T')")

    assert result.final is not None
    assert 200_000 <= len(result.final) < 201_000
    assert result.final.startswith("Haaa")
    assert result.final.endswith("aaT")
    assert "characters cut" in result.final


@pytest.mark.docker
def test_final_takes_its_value_by_the_name_answer(session: DockerCodeSession):
    assert session.run("python", "FINAL(answer=42)").final == "42"
