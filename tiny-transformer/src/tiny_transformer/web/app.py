"""The web server: the page, and the API that runs the model for it.

Dependency direction: app -> runs, tour. This file only reads requests and shapes
errors; the work is in `runs.py`.
"""

from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from tiny_transformer.model.gpt import TinyGPT
from tiny_transformer.model.tokenizer import END, Tokenizer
from tiny_transformer.web.runs import RunError, RunOptions, generate_words, run_prompt
from tiny_transformer.web.tour import tour_json

STATIC = Path(__file__).parent / "static"
DEFAULT_PROMPT = "the capital of poland is"
LARGEST_SEED = 2**63 - 1
"""The biggest seed torch accepts without an error."""


class RunBody(BaseModel):
    """The request body of /api/run. Blocks and heads are numbered from 1."""

    prompt: str
    heads_off: list[tuple[int, int]] = []
    """Pairs of [block, head]."""
    blocks_off: list[int] = []
    temperature: float = 1.0
    seed: int = Field(default=0, ge=0, le=LARGEST_SEED)

    def options(self) -> RunOptions:
        """The same request, as the options `runs.py` takes."""
        return RunOptions(
            prompt=self.prompt,
            heads_off=self.heads_off,
            blocks_off=self.blocks_off,
            temperature=self.temperature,
            seed=self.seed,
        )


class GenerateBody(RunBody):
    """The request body of /api/generate."""

    words: int = Field(default=15, ge=1)
    picker: Literal["likeliest", "random"] = "likeliest"


def error_response(message: str, unknown_words: list[str]) -> JSONResponse:
    """The one error shape of the API, with HTTP status 400."""
    return JSONResponse(
        status_code=400, content={"message": message, "unknown_words": unknown_words}
    )


def validation_message(error: RequestValidationError) -> str:
    """A plain sentence naming the first bad field."""
    first = error.errors()[0]
    field = ".".join(str(part) for part in first["loc"] if part != "body")
    if field == "":
        return f"The request is not valid: {first['msg']}."
    return f"The request is not valid: {field}: {first['msg']}."


def create_app(model: TinyGPT, tokenizer: Tokenizer) -> FastAPI:
    """Build the app for one loaded model."""
    # No /docs, /redoc or openapi.json: their pages load scripts from a CDN.
    app = FastAPI(
        title="Tiny Transformer", docs_url=None, redoc_url=None, openapi_url=None
    )

    @app.exception_handler(RunError)
    def handle_run_error(request: Request, error: RunError) -> JSONResponse:
        return error_response(error.message, error.unknown_words)

    @app.exception_handler(RequestValidationError)
    def handle_validation_error(
        request: Request, error: RequestValidationError
    ) -> JSONResponse:
        return error_response(validation_message(error), [])

    @app.get("/")
    def index() -> FileResponse:
        return FileResponse(STATIC / "index.html")

    @app.get("/api/info")
    def info() -> dict:
        config = model.config
        return {
            "words": [word for word in tokenizer.words if word != END],
            "sizes": {
                "vocab": config.vocab_size,
                "width": config.width,
                "blocks": config.blocks,
                "heads": config.heads,
                "patterns": config.patterns,
                "context": config.context,
            },
            "prompt_limit": config.context - 1,
            "default_prompt": DEFAULT_PROMPT,
            "tour": tour_json(),
        }

    @app.post("/api/run")
    def run(body: RunBody) -> dict:
        return run_prompt(model, tokenizer, body.options())

    @app.post("/api/generate")
    def generate(body: GenerateBody) -> dict:
        return generate_words(model, tokenizer, body.options(), body.words, body.picker)

    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    return app
