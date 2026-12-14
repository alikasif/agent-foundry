from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from tiny_transformer.model.gpt import TinyGPT
from tiny_transformer.model.tokenizer import Tokenizer
from tiny_transformer.web.app import STATIC, create_app
from tiny_transformer.web.tour import tour_json

Loaded = tuple[TinyGPT, Tokenizer]
PAGE_FILES = ["index.html", "app.js", "tour.js", "style.css"]


@pytest.fixture(scope="module")
def client(loaded: Loaded) -> TestClient:
    model, tokenizer = loaded
    return TestClient(create_app(model, tokenizer))


def test_page_files_served(client: TestClient):
    page = client.get("/")
    assert page.status_code == 200
    assert '<script src="/static/app.js"' in page.text
    app_at = page.text.index('src="/static/app.js"')
    assert app_at < page.text.index('src="/static/tour.js"')  # tour.js loads second
    assert '<script src="/static/tour.js"' in page.text
    assert '<link rel="stylesheet" href="/static/style.css"' in page.text
    assert client.get("/static/app.js").status_code == 200
    assert client.get("/static/tour.js").status_code == 200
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


def test_tour_ui_present():
    source = (STATIC / "tour.js").read_text(encoding="utf-8")
    for text in ["Start tour", "Step ", "Try it", "about the Poland prompt"]:
        assert text in source
    for text in ["Back", "Next", "End tour", "requires.temperature"]:
        assert text in source


def test_tour_button_is_enabled_by_the_tour_script():
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    assert "disabled" not in html.split('id="tour-button"')[1].split(">")[0]


def test_readme_mentions_serve():
    readme = (Path(__file__).parents[2] / "README.md").read_text(encoding="utf-8")
    assert "uv run tiny serve" in readme
    for text in ["Interactive page", "512 bytes", "Italy"]:
        assert text in readme


def test_temperature_input_accepts_any_decimal():
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    tag = html.split('id="temperature"')[1].split(">")[0]
    assert 'step="any"' in tag  # step="0.1" would block 0.25 on submit
    seed = html.split('id="seed"')[1].split(">")[0]
    assert 'step="1"' in seed


def test_page_wording_and_server_error_fallback():
    app = (STATIC / "app.js").read_text(encoding="utf-8")
    assert "Fix the problem above" in app
    assert "Fix the prompt above" not in app
    assert "The server had an error (HTTP" in app
    assert "before feed-forward" in app and "after feed-forward" in app
    assert "(temperature 1" in app


def test_notes_are_checked_against_the_run_on_screen():
    source = (STATIC / "tour.js").read_text(encoding="utf-8")
    start = source.index("function noteApplies")
    body = source[start : source.index("\n}\n", start)]
    assert "state.run" in body
    assert "state.switches" not in body
    assert "state.prompt" not in body
    assert "state.temperature" not in body
    assert "state.temperature = 1.0;" in source  # startTour resets it
