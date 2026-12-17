"""web_search from code, through the real driver in a container."""

from collections.abc import Iterator
from pathlib import Path

import pytest

from mini_harness.codeact.search import BlockSearch
from mini_harness.sandbox.base import CodeResult
from mini_harness.sandbox.docker.session import DockerCodeSession, docker_code_session
from tests.fakes import FakeSearch

IMAGE = "python:3.13-slim"
TIMEOUT = 60
PAGE = {"title": "Python", "url": "https://python.org", "content": "3.14"}


@pytest.fixture
def session(tmp_path: Path) -> Iterator[DockerCodeSession]:
    with docker_code_session(tmp_path, IMAGE, network=False) as running:
        yield running


def search_for_one_block(client: FakeSearch, shown: list[str]) -> BlockSearch:
    return BlockSearch(client, shown.append)


@pytest.mark.docker
def test_the_code_gets_the_results_of_the_search_though_it_has_no_network(
    session: DockerCodeSession,
):
    client = FakeSearch({"results": [PAGE]})
    shown: list[str] = []

    result = session.run(
        "python",
        "print(web_search('python release', 2))",
        TIMEOUT,
        search_for_one_block(client, shown),
    )

    assert result == CodeResult(f"[{PAGE}]\n", "", None, None)
    assert client.searches == [("python release", 2)]
    assert shown == ["python release"]


@pytest.mark.docker
@pytest.mark.parametrize("count", [0, 11, -1])
def test_max_results_out_of_range_is_a_search_error_in_the_code(
    count: int, session: DockerCodeSession
):
    client = FakeSearch()
    code = f"""\
try:
    web_search('x', {count})
except SearchError as error:
    print(error)
"""

    result = session.run("python", code, TIMEOUT, search_for_one_block(client, []))

    assert result.stdout == "max_results must be from 1 to 10\n"
    assert client.searches == []


@pytest.mark.docker
def test_the_twenty_first_search_fails_and_the_next_block_can_search_again(
    session: DockerCodeSession,
):
    client = FakeSearch({"results": [PAGE]})
    code = """\
for number in range(21):
    try:
        web_search(f'q{number}')
    except SearchError as error:
        print(number, error)
"""

    first = session.run("python", code, TIMEOUT, search_for_one_block(client, []))
    second = session.run(
        "python",
        "print(len(web_search('again')))",
        TIMEOUT,
        search_for_one_block(client, []),
    )

    assert first.stdout == "20 at most 20 searches in one block\n"
    assert second.stdout == "1\n"
    assert len(client.searches) == 21
