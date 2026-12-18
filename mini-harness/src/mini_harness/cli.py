import argparse
import io
import os
import sys
from collections.abc import Callable, Iterator, Sequence
from contextlib import AbstractContextManager, ExitStack, contextmanager
from pathlib import Path

from langgraph.graph.state import CompiledStateGraph
from tavily import TavilyClient

from mini_harness.agent.graph import build_agent
from mini_harness.agent.prompt import system_prompt
from mini_harness.agent.steps import Save
from mini_harness.codeact.graph import build_code_agent
from mini_harness.codeact.observation import STOP_SEQUENCE
from mini_harness.codeact.prompt import code_prompt
from mini_harness.karen.inspect import Karen
from mini_harness.model.openrouter import openrouter_model
from mini_harness.router.choose import Mode
from mini_harness.router.conversation import OTHER_MODE_NOTE, Conversation
from mini_harness.sandbox.docker.container import SandboxStartError, docker_sandbox
from mini_harness.sandbox.docker.session import docker_code_session
from mini_harness.terminal.chat import Workbench, chat, run_turn
from mini_harness.terminal.render import CodePrinter, KarenPrinter
from mini_harness.tools.registry import ToolContext, build_tools
from mini_harness.tools.web_search.tool import SearchClient
from mini_harness.workspace.outputs import OutputsStartError, saved_outputs
from mini_harness.workspace.paths import Workspace, find_git, has_git_part

API_KEY_VARIABLE = "OPENROUTER_API_KEY"
SEARCH_KEY_VARIABLE = "TAVILY_API_KEY"
MODEL_VARIABLE = "MODEL"
KAREN_MODEL_VARIABLE = "KAREN_MODEL"
# From another company than the usual working models, so she is not fooled by the
# same mistakes.
DEFAULT_KAREN_MODEL = "qwen/qwen4-35b-a3b"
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
        "--karen-model",
        default=os.environ.get(KAREN_MODEL_VARIABLE, "").strip() or DEFAULT_KAREN_MODEL,
        help="OpenRouter model id of Karen, who inspects the work after a message "
        f"that changed files (default: ${KAREN_MODEL_VARIABLE}, else %(default)s)",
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
    parser.add_argument(
        "--mode",
        choices=["auto", *AGENT_OPENERS],
        default="auto",
        help="auto: the model picks react or codeact for each message; "
        "react: the model calls tools; codeact: the model writes Python, bash "
        "or awk code that runs in the container (default: %(default)s)",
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


def talk(conversation: Conversation, task: str | None, work: Workbench) -> None:
    """Run the one task if there is one, otherwise chat."""
    if task is not None:
        run_turn(conversation, task, work)
    else:
        chat(conversation, work)


def with_mode_note(args: argparse.Namespace, prompt: str) -> str:
    """In auto, the loops are told that some answers come from the other one."""
    return f"{prompt}\n{OTHER_MODE_NOTE}" if args.mode == "auto" else prompt


@contextmanager
def react_agent(
    args: argparse.Namespace, workspace: Workspace, search: SearchClient, save: Save
) -> Iterator[CompiledStateGraph]:
    """The ReAct loop: the model calls tools, and bash runs in a container."""
    print("Starting the container...", file=sys.stderr)
    with docker_sandbox(workspace.root, args.image, args.network) as sandbox:
        tools = build_tools(ToolContext(workspace, sandbox, search))
        yield build_agent(
            openrouter_model(args.model, tools),
            tools,
            with_mode_note(args, system_prompt(args.network)),
            save,
            args.max_steps,
        )


@contextmanager
def codeact_agent(
    args: argparse.Namespace, workspace: Workspace, search: SearchClient, save: Save
) -> Iterator[CompiledStateGraph]:
    """The CodeAct loop: the model writes code that runs in a container."""
    with docker_code_session(workspace.root, args.image, args.network) as session:
        yield build_code_agent(
            openrouter_model(args.model, stop=[STOP_SEQUENCE]),
            session,
            search,
            CodePrinter(),
            with_mode_note(args, code_prompt(args.network)),
            save,
            args.max_steps,
        )


AgentOpener = Callable[
    [argparse.Namespace, Workspace, SearchClient, Save],
    AbstractContextManager[CompiledStateGraph],
]
AGENT_OPENERS: dict[Mode, AgentOpener] = {
    "react": react_agent,
    "codeact": codeact_agent,
}


def karen_workbench(
    args: argparse.Namespace, workspace: Workspace, search: SearchClient
) -> Workbench:
    """Karen with her own model, and the printer that shows her verdicts.

    Her container starts only when she inspects something.
    """
    printer = KarenPrinter()
    karen = Karen(
        workspace.root,
        args.image,
        args.network,
        openrouter_model(args.karen_model, stop=[STOP_SEQUENCE]),
        search,
        printer,
    )
    return Workbench(workspace.root, karen, printer)


@contextmanager
def open_conversation(
    args: argparse.Namespace, workspace: Workspace, search: SearchClient
) -> Iterator[Conversation]:
    """Start the loops the mode needs. In auto, a router model picks one per message."""
    modes: list[Mode] = list(AGENT_OPENERS) if args.mode == "auto" else [args.mode]
    with ExitStack() as stack:
        # First in, so last out: the outputs are cleared after the containers end.
        store = stack.enter_context(saved_outputs(workspace))
        agents = {
            mode: stack.enter_context(
                AGENT_OPENERS[mode](args, workspace, search, store.save)
            )
            for mode in modes
        }
        router = openrouter_model(args.model) if args.mode == "auto" else None
        yield Conversation(agents, router)


def main(argv: Sequence[str] | None = None) -> int:
    use_utf8_output()
    strip_api_keys()
    args = parse_args(argv)
    workspace = Workspace(args.workspace)
    try:
        if problem := git_problem(workspace):
            print(problem, file=sys.stderr)
            return START_FAILED_EXIT_CODE
        search: SearchClient = TavilyClient(api_key=os.environ[SEARCH_KEY_VARIABLE])
        with open_conversation(args, workspace, search) as conversation:
            talk(conversation, args.task, karen_workbench(args, workspace, search))
    except (SandboxStartError, OutputsStartError) as error:
        print(f"mini-harness: {error}", file=sys.stderr)
        return START_FAILED_EXIT_CODE
    except KeyboardInterrupt:
        return CTRL_C_EXIT_CODE
    return 0
