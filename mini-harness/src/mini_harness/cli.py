import argparse
import io
import os
import sys
from collections.abc import Sequence
from pathlib import Path

from mini_harness.agent.graph import build_agent
from mini_harness.agent.prompt import system_prompt
from mini_harness.model.openrouter import openrouter_model
from mini_harness.terminal.chat import chat, run_turn
from mini_harness.tools.registry import ToolContext, build_tools
from mini_harness.workspace.paths import Workspace

API_KEY_VARIABLE = "OPENROUTER_API_KEY"
MODEL_VARIABLE = "MODEL"
CTRL_C_EXIT_CODE = 130


def use_utf8_output() -> None:
    """Stop emoji crashing output piped to a file on Windows (default cp1252)."""
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(encoding="utf-8")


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
    return args


def main(argv: Sequence[str] | None = None) -> int:
    use_utf8_output()
    args = parse_args(argv)
    tools = build_tools(ToolContext(Workspace(args.workspace)))
    agent = build_agent(
        openrouter_model(args.model, tools), tools, system_prompt(), args.max_steps
    )
    try:
        if args.task is not None:
            run_turn(agent, args.task)
        else:
            chat(agent)
    except KeyboardInterrupt:
        return CTRL_C_EXIT_CODE
    return 0
