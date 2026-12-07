"""What the model may send that SQLite would not take, and surprises in the store."""

import asyncio
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from harness.memory.store import MemoryStore
from harness.tools.memory.tool import make_memory_tools

A = "aaaaaaaaaaaa"


@pytest.fixture
def store(tmp_path: Path) -> Iterator[MemoryStore]:
    opened = MemoryStore(tmp_path / "memory.db")
    yield opened
    opened.close()


def call(store: MemoryStore, name: str, **arguments: Any) -> dict:
    return asyncio.run(make_memory_tools(store, A, str)[name](**arguments))


@pytest.mark.parametrize("name", ["update", "forget"])
def test_an_id_too_big_for_sqlite_is_refused(store: MemoryStore, name: str) -> None:
    arguments = {"note": "text"} if name == "update" else {}

    result = call(store, name, id=2**64, **arguments)

    assert "id" in result["error"]


def test_a_lone_surrogate_is_replaced_and_is_no_crash(store: MemoryStore) -> None:
    result = call(store, "remember", note="bad \ud800 text", keywords=["k\udfff"])

    note = store.get(A, result["id"])
    assert note is not None
    assert (note.text, note.keywords) == ("bad ? text", ["k?"])
    changed = call(
        store, "update", id=result["id"], note="worse \ud800", keywords=["\ud800"]
    )
    assert changed == {"id": result["id"], "updated": True, "text": "worse ?"}
    assert call(store, "recall", query="worse \ud800") == {
        "notes": [
            {
                "id": result["id"],
                "scope": "project",
                "text": "worse ?",
                "keywords": ["?"],
            }
        ]
    }


def test_a_surprise_inside_the_store_is_an_error_result_not_an_exception(
    store: MemoryStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    def boom(*args: Any, **kwargs: Any) -> None:
        raise RuntimeError("SELECT * FROM notes")

    for method in ("search", "count", "add", "update", "delete", "touch"):
        monkeypatch.setattr(store, method, boom)

    results = [
        call(store, "remember", note="a note"),
        call(store, "recall", query="a note"),
        call(store, "update", id=1, note="a note"),
        call(store, "forget", id=1),
    ]

    assert all(list(result) == ["error"] for result in results)
    assert not any("SELECT" in result["error"] for result in results)
