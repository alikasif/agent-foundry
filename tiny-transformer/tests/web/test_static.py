from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from tiny_transformer.model.gpt import TinyGPT
from tiny_transformer.model.tokenizer import Tokenizer
from tiny_transformer.web.app import STATIC, create_app
from tiny_transformer.web.tour import tour_json

Loaded = tuple[TinyGPT, Tokenizer]
PAGE_FILES = ["index.html", "app.js", "style.css"]


@pytest.fixture(scope="module")
def client(loaded: Loaded) -> TestClient:
    model, tokenizer = loaded
    return TestClient(create_app(model, tokenizer))


def test_page_files_served(client: TestClient):
    page = client.get("/")
    assert page.status_code == 200
    assert '<script src="/static/app.js"' in page.text
    assert '<link rel="stylesheet" href="/static/style.css"' in page.text
    assert client.get("/static/app.js").status_code == 200
    assert client.get("/static/style.css").status_code == 200


@pytest.mark.parametrize("name", PAGE_FILES)
def test_page_has_no_external_urls(name: str):
    text = (STATIC / name).read_text(encoding="utf-8")
    assert "http://" not in text
    assert "https://" not in text


def test_every_tour_view_has_a_renderer():
    source = Path(STATIC / "app.js").read_text(encoding="utf-8")
    start = source.index("const VIEWS = {")
    views = source[start : source.index("};", start)]
    for view in {step["view"] for step in tour_json()}:
        assert f"{view}:" in views
