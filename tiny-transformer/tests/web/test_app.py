import math

import pytest
from fastapi.testclient import TestClient

from tiny_transformer.model.gpt import TinyGPT
from tiny_transformer.model.tokenizer import Tokenizer
from tiny_transformer.web.app import create_app

POLAND = "the capital of poland is"
Loaded = tuple[TinyGPT, Tokenizer]


@pytest.fixture(scope="module")
def client(loaded: Loaded) -> TestClient:
    model, tokenizer = loaded
    return TestClient(create_app(model, tokenizer))


def body(**changes) -> dict:
    return {
        "prompt": POLAND,
        "heads_off": [],
        "blocks_off": [],
        "temperature": 1.0,
        "seed": 0,
    } | changes


def test_index_served(client: TestClient):
    response = client.get("/")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert 'id="app"' in response.text


def test_static_served(client: TestClient):
    response = client.get("/static/index.html")
    assert response.status_code == 200


def test_info(client: TestClient):
    info = client.get("/api/info").json()
    assert len(info["words"]) == 28
    assert "<end>" not in info["words"]
    assert info["sizes"] == {
        "vocab": 29,
        "width": 32,
        "blocks": 2,
        "heads": 2,
        "patterns": 128,
        "context": 16,
    }
    assert info["prompt_limit"] == 15
    assert info["default_prompt"] == POLAND
    assert len(info["tour"]) == 8


def test_run_ok(client: TestClient):
    response = client.post("/api/run", json=body())
    assert response.status_code == 200
    assert response.json()["final"]["likeliest"] == "warsaw"


def test_run_unknown_word_400(client: TestClient):
    response = client.post("/api/run", json=body(prompt="the capital of mars is"))
    assert response.status_code == 400
    assert response.json()["unknown_words"] == ["mars"]
    assert "mars" in response.json()["message"]


def test_run_bad_switch_400(client: TestClient):
    response = client.post("/api/run", json=body(heads_off=[[3, 1]]))
    assert response.status_code == 400
    assert "Blocks are numbered 1 to 2" in response.json()["message"]
    assert response.json()["unknown_words"] == []


@pytest.mark.parametrize("temperature", [0, "abc", -1])
def test_run_bad_temperature_400(client: TestClient, temperature):
    response = client.post("/api/run", json=body(temperature=temperature))
    assert response.status_code == 400
    result = response.json()
    assert result["unknown_words"] == []
    assert "emperature" in result["message"]


def test_run_missing_prompt_400(client: TestClient):
    response = client.post("/api/run", json={})
    assert response.status_code == 400
    assert "prompt" in response.json()["message"]


def test_run_malformed_switch_400(client: TestClient):
    response = client.post("/api/run", json=body(heads_off=[[1]]))
    assert response.status_code == 400
    assert "heads_off" in response.json()["message"]


def test_generate_ok(client: TestClient):
    response = client.post("/api/generate", json=body(picker="random", seed=1, words=5))
    assert response.status_code == 200
    steps = response.json()["steps"]
    assert steps
    for step in steps:
        assert step["cache_bytes"] == step["cached_tokens"] * 512


def test_generate_defaults(client: TestClient):
    response = client.post("/api/generate", json=body())
    assert response.status_code == 200
    assert response.json()["steps"][0]["word"] == "warsaw"


def test_generate_bad_words_and_picker_400(client: TestClient):
    assert client.post("/api/generate", json=body(words=0)).status_code == 400
    assert client.post("/api/generate", json=body(picker="best")).status_code == 400


@pytest.mark.parametrize("path", ["/docs", "/redoc", "/openapi.json"])
def test_no_generated_docs_pages(client: TestClient, path: str):
    # FastAPI's docs pages load scripts from a CDN; the page must work offline.
    assert client.get(path).status_code == 404


@pytest.mark.parametrize("temperature", [1e-40, 1e-60])
def test_tiny_temperature_runs_not_500(client: TestClient, temperature: float):
    response = client.post("/api/run", json=body(temperature=temperature))
    assert response.status_code == 200
    final = response.json()["final"]
    assert final["likeliest"] == "warsaw"
    assert final["random_pick"] == "warsaw"
    assert all(math.isfinite(entry["probability"]) for entry in final["top"])


@pytest.mark.parametrize("temperature", [1e-40, 1e-60])
def test_tiny_temperature_generate_random_not_500(
    client: TestClient, temperature: float
):
    response = client.post(
        "/api/generate", json=body(picker="random", temperature=temperature, words=5)
    )
    assert response.status_code == 200
    steps = response.json()["steps"]
    assert steps
    for step in steps:
        assert math.isfinite(step["probability"])
        assert all(math.isfinite(entry["probability"]) for entry in step["top"])
