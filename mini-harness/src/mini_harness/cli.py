import argparse
import io
import os
import sys
from collections.abc import Sequence
from pathlib import Path

from tavily import TavilyClient

from mini_harness.agent.graph import build_agent
from mini_harness.agent.prompt import system_prompt
from mini_harness.model.openrouter import openrouter_model
from mini_harness.sandbox.docker.container import SandboxStartError, docker_sandbox
from mini_harness.terminal.chat import chat, run_turn
from mini_harness.tools.registry import ToolContext, build_tools
from mini_harness.tools.web_search.tool import SearchClient
from mini_harness.workspace.paths import Workspace, find_git, has_git_part

API_KEY_VARIABLE = "OPENROUTER_API_KEY"
SEARCH_KEY_VARIABLE = "TAVILY_API_KEY"
MODEL_VARIABLE = "MODEL"
CTRL_C_EXIT_CODE = 130
START_FAILED_EXIT_CODE = 1
GIT_FOUND = """\
mini-harness: the workspace contains a git repository: {git}
The agent's commands could change or delete it, so mini-harness won't start here.
Use a folder without .git, or a copy of the project with .git removed."""
INSIDE_GIT = """\
mini-harness: the workspace is inside a .git folder: {root}
The agent's commands could change or delete the repository, so mini-harness won't start here.
Use a folder outside .git."""


def use_utf8_output() -> None:
    """Stop emoji crashing output piped to a file on Windows (default cp1252).

    Text that cannot be encoded at all, such as a lone surrogate the model sent,
    prints as "?" instead of ending the session.
    """
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(encoding="utf-8", errors="replace")


def strip_api_keys() -> None:
    """Remove stray whitespace, such as a trailing newline, from the API keys.

    requests rejects a header value ending in a line ending, and its error message
    quotes the whole header, key included. Stripping the environment once, up front,
    also covers ChatOpenRouter, which reads its key from there itself.
    """
    for name in (API_KEY_VARIABLE, SEARCH_KEY_VARIABLE):
        if name in os.environ:
            os.environ[name] = os.environ[name].strip()


def parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="mini-harness")
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument(
        "--model",
        default=os.environ.get(MODEL_VARIABLE),
        help=f"OpenRouter model id (default: ${MODEL_VARIABLE})",
    )
    parser.add_argument(
        "--max-steps",
        type=int,
        default=30,
        help="most model calls per message (default: %(default)s)",
    )
    parser.add_argument(
        "--network",
        action="store_true",
        help="let commands use the network (default: off)",
    )
    parser.add_argument(
        "--image",
        default="python:3.13-slim",
        help="Docker image commands run in (default: %(default)s)",
    )
    parser.add_argument("task", nargs="?", help="run this one task, then exit")
    args = parser.parse_args(argv)
    if args.task is not None and not args.task.strip():
        parser.error("task must not be blank")
    if not args.model:
        parser.error(f"give --model or set the {MODEL_VARIABLE} environment variable")
    if args.max_steps < 1:
        parser.error("--max-steps must be at least 1")
    if not args.workspace.is_dir():
        parser.error(f"workspace folder not found: {args.workspace}")
    if not os.environ.get(API_KEY_VARIABLE):
        parser.error(f"{API_KEY_VARIABLE} is not set")
    if not os.environ.get(SEARCH_KEY_VARIABLE):
        parser.error(f"{SEARCH_KEY_VARIABLE} is not set")
    return args


def git_problem(workspace: Workspace) -> str | None:
    """Why the workspace cannot be used because of `.git`, or None if it can."""
    if has_git_part(workspace.root):
        return INSIDE_GIT.format(root=workspace.root)
    try:
        git = find_git(workspace.root)
    except OSError as error:
        return f"mini-harness: could not check the workspace for .git: {error}"
    return None if git is None else GIT_FOUND.format(git=git)


def main(argv: Sequence[str] | None = None) -> int:
    use_utf8_output()
    strip_api_keys()
    args = parse_args(argv)
    workspace = Workspace(args.workspace)
    try:
        if problem := git_problem(workspace):
            print(problem, file=sys.stderr)
            return START_FAILED_EXIT_CODE
        print("Starting the container...", file=sys.stderr)
        with docker_sandbox(workspace.root, args.image, args.network) as sandbox:
            # TavilyClient.search does match SearchClient, but its parameters are
            # typed "str = None", which pyright rejects. Its code is not ours to fix.
            search: SearchClient = TavilyClient(api_key=os.environ[SEARCH_KEY_VARIABLE])  # pyright: ignore[reportAssignmentType]
            tools = build_tools(ToolContext(workspace, sandbox, search))
            agent = build_agent(
                openrouter_model(args.model, tools),
                tools,
                system_prompt(args.network),
                args.max_steps,
            )
            if args.task is not None:
                run_turn(agent, args.task)
            else:
                chat(agent)
    except SandboxStartError as error:
        print(f"mini-harness: {error}", file=sys.stderr)
        return START_FAILED_EXIT_CODE
    except KeyboardInterrupt:
        return CTRL_C_EXIT_CODE
    return 0
