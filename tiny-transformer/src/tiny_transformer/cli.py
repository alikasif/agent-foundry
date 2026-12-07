"""The `tiny` command. It reads the arguments and calls the code that does the work."""

import argparse
import io
import sys
from pathlib import Path
from typing import NoReturn

from tiny_transformer.model.checkpoint import load_checkpoint, save_checkpoint
from tiny_transformer.model.tokenizer import PromptError
from tiny_transformer.training.train import train
from tiny_transformer.walkthrough.steps import make_demo, run

DEFAULT_CHECKPOINT = Path(__file__).parents[2] / "checkpoints" / "tiny.pt"
"""<project>/checkpoints/tiny.pt, wherever the command is run from."""

DEFAULT_PROMPT = "the capital of poland is"

REPORT_EVERY = 100


def print_loss(step: int, loss: float) -> None:
    """Print the loss every REPORT_EVERY steps."""
    if step % REPORT_EVERY == 0:
        print(f"step {step:5d}  loss {loss:.4f}")


def use_utf8_output() -> None:
    """Print as UTF-8, so the bars (█) work on a Windows console set to cp1252."""
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(encoding="utf-8")


def fail(message: str) -> NoReturn:
    """Print one line to stderr and exit with code 2, the code for bad arguments."""
    print(f"tiny: {message}", file=sys.stderr)
    raise SystemExit(2)


def wait_for_enter() -> None:
    """Pause the demo until the viewer presses Enter."""
    input("\n[Enter] next step, [Ctrl+C] quit ")


def do_nothing() -> None:
    """The pause used by --no-pause."""


def demo(args: argparse.Namespace) -> None:
    """Show the walkthrough for one prompt."""
    if not args.checkpoint.exists():
        fail(f"no trained weights at {args.checkpoint}. Run `uv run tiny train` first.")
    model, tokenizer = load_checkpoint(args.checkpoint)
    try:
        shown = make_demo(model, tokenizer, args.prompt, args.seed)
    except PromptError as error:
        fail(str(error))
    pause = do_nothing if args.no_pause else wait_for_enter
    try:
        run(shown, pause)
    except (EOFError, KeyboardInterrupt):
        print()  # leave the terminal on a fresh line, and say nothing else


def main(argv: list[str] | None = None) -> None:
    """Read the command line and run `train` or `demo`."""
    use_utf8_output()
    parser = argparse.ArgumentParser(prog="tiny", description="A very small GPT.")
    commands = parser.add_subparsers(dest="command", required=True)

    train_command = commands.add_parser("train", help="train the model and save it")
    train_command.add_argument(
        "--checkpoint",
        type=Path,
        default=DEFAULT_CHECKPOINT,
        help="where to save the weights (default: %(default)s)",
    )

    demo_command = commands.add_parser(
        "demo", help="walk through how the model picks the next word"
    )
    demo_command.add_argument(
        "prompt",
        nargs="?",
        default=DEFAULT_PROMPT,
        help="the start of a sentence (default: %(default)r)",
    )
    demo_command.add_argument(
        "--no-pause", action="store_true", help="run all steps without waiting"
    )
    demo_command.add_argument(
        "--seed", type=int, default=0, help="seed for the random picks (default: 0)"
    )
    demo_command.add_argument(
        "--checkpoint",
        type=Path,
        default=DEFAULT_CHECKPOINT,
        help="the weights to load (default: %(default)s)",
    )

    args = parser.parse_args(argv)
    if args.command == "train":
        model, tokenizer = train(report=print_loss)
        save_checkpoint(args.checkpoint, model, tokenizer)
        print(f"saved to {args.checkpoint}")
    elif args.command == "demo":
        demo(args)
