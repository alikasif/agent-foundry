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

API_KEY_VARIABLE = "OPENROUTER_API_KEY"
CTRL_C_EXIT_CODE = 130


def use_utf8_output() -> None:
    """Stop emoji crashing output piped to a file on Windows (default cp1252)."""
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(encoding="utf-8")


def parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="mini-harness")
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--model", required=True, help="OpenRouter model id")
    parser.add_argument("task", nargs="?", help="run this one task, then exit")
    args = parser.parse_args(argv)
    if args.task is not None and not args.task.strip():
        parser.error("task must not be blank")
    if not args.workspace.is_dir():
        parser.error(f"workspace folder not found: {args.workspace}")
    if not os.environ.get(API_KEY_VARIABLE):
        parser.error(f"{API_KEY_VARIABLE} is not set")
    return args


def main(argv: Sequence[str] | None = None) -> int:
    use_utf8_output()
    args = parse_args(argv)
    agent = build_agent(openrouter_model(args.model), system_prompt())
    try:
        if args.task is not None:
            run_turn(agent, args.task)
        else:
            chat(agent)
    except KeyboardInterrupt:
        return CTRL_C_EXIT_CODE
    return 0
