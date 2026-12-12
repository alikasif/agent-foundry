"""The ``sih`` command: parse, check the setup, and start the chat."""

import argparse
import os
import sys
from contextlib import AbstractAsyncContextManager
from datetime import UTC, datetime
from pathlib import Path

from dotenv import load_dotenv
from rich.console import Console

from harness.agent.model import build_llm, model_settings
from harness.agent.planning import open_look
from harness.agent.session import ChatSession, open_session
from harness.chat.goal.command import goal_command
from harness.chat.render import say
from harness.chat.terminal import run_chat
from harness.memory.keys import project_key
from harness.memory.store import MemoryStore, MemoryStoreError
from harness.metering.estimate import load_history
from harness.metering.pricing import lookup_price
from harness.sandbox.container import SandboxError, ensure_image
from harness.search.registry import build_search
from harness.trace.redact import env_secrets, redact
from harness.trace.writer import TraceWriter
from harness.workspace.source import WorkspaceError, check_source

PROJECT = Path(__file__).parents[2]
SESSIONS = Path.home() / ".sih" / "sessions"
MEMORY_DB = Path.home() / ".sih" / "memory.db"


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="sih", description="A coding agent that works on a copy of your folder."
    )
    commands = parser.add_subparsers(dest="command", required=True)
    chat = commands.add_parser("chat", help="chat about a folder")
    chat.add_argument("folder", type=Path, help="the folder to work on a copy of")
    chat.add_argument(
        "--no-network", action="store_true", help="give the sandbox no network"
    )
    return parser


def _open_memory(console: Console) -> MemoryStore | None:
    """The notes of every chat, or None, with one line, if they cannot be opened."""
    try:
        return MemoryStore(MEMORY_DB)
    except MemoryStoreError as error:
        say(console, f"{error}; the chat goes on without memory")
        return None


def _redacted(text: str) -> str:
    """``text`` without the secrets that are in the environment now."""
    return redact(text, env_secrets())


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    # A pipe may not take every character; an escape is better than a crash.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="backslashreplace")
    console = Console()
    try:
        folder = check_source(args.folder)
        # The project's own file only: never one in the folder or where you are.
        load_dotenv(PROJECT / ".env")
        if not os.environ.get("OPENROUTER_API_KEY"):
            say(console, f"set OPENROUTER_API_KEY, e.g. in {PROJECT / '.env'}")
            return 2
        say(console, "building the sandbox image if it is missing...")
        image_dir = PROJECT / "image"
        ensure_image(image_dir)
        settings = model_settings(os.environ)
        llm = build_llm(settings)
        # Once, before the chat's event loop runs; a failure only hides the dollars.
        price = lookup_price(settings.model_id, settings.provider)
        if price is None:
            say(console, "price unknown: dollar figures show as $?")
        search = build_search(os.environ)  # None without a key: no web_search tool
        traces = PROJECT / "sessions"
        history = load_history(traces)  # never raises; a missing folder is fine
        started = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
        trace = TraceWriter(traces / f"{started}.jsonl", env_secrets())

        memory = _open_memory(console)
        project = project_key(folder)

        def make_session() -> AbstractAsyncContextManager[ChatSession]:
            say(console, f"copying {folder}...")
            return open_session(
                llm,
                folder,
                network=not args.no_network,
                image_dir=image_dir,
                sessions_dir=Path(os.environ.get("SIH_SESSIONS") or SESSIONS),
                search=search,
                memory=memory,
                project=project,
                redact=_redacted,
            )

        goal = goal_command(
            lambda copy: open_look(
                llm,
                copy,
                network=not args.no_network,
                image_dir=image_dir,
                search=search,
                memory=memory,
                project=project,
            ),
            price is not None,
        )

        try:
            run_chat(
                make_session,
                console,
                trace,
                price=price,
                history=history,
                memory=memory,
                project=project,
                extra_commands=[goal],
            )
        finally:
            if memory is not None:
                memory.close()
    except (WorkspaceError, SandboxError, OSError) as error:
        say(console, " ".join(str(error).split()))
        return 2
    except KeyboardInterrupt:
        say(console, "interrupted")
        return 130
    return 0
