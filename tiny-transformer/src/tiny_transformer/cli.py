"""The `tiny` command. It reads the arguments and calls the code that does the work."""

import argparse
from pathlib import Path

from tiny_transformer.model.checkpoint import save_checkpoint
from tiny_transformer.training.train import train

DEFAULT_CHECKPOINT = Path(__file__).parents[2] / "checkpoints" / "tiny.pt"
"""<project>/checkpoints/tiny.pt, wherever the command is run from."""

REPORT_EVERY = 100


def print_loss(step: int, loss: float) -> None:
    """Print the loss every REPORT_EVERY steps."""
    if step % REPORT_EVERY == 0:
        print(f"step {step:5d}  loss {loss:.4f}")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="tiny", description="A very small GPT.")
    commands = parser.add_subparsers(dest="command", required=True)

    train_command = commands.add_parser("train", help="train the model and save it")
    train_command.add_argument(
        "--checkpoint",
        type=Path,
        default=DEFAULT_CHECKPOINT,
        help="where to save the weights (default: %(default)s)",
    )

    args = parser.parse_args(argv)
    if args.command == "train":
        model, tokenizer = train(report=print_loss)
        save_checkpoint(args.checkpoint, model, tokenizer)
        print(f"saved to {args.checkpoint}")
