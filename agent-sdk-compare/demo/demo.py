"""Run one SDK's refund agent live through the 6 demo scenarios and save a transcript.

Usage, from inside an SDK's folder (so its venv is used):
    uv run python ../../demo/demo.py --sdk <id> [--model <id>] [--scenario N ...]
                                     [--interactive]
"""

import argparse
import asyncio
import importlib
import io
import json
import logging
import os
import shutil
import sys
import urllib.request
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

from refund_core.contract import (
    AwaitingApproval,
    Completed,
    Event,
    Outcome,
    RefundAgent,
    RefundRequest,
)
from refund_core.guardrails import contains_card_number, redact_card_numbers
from refund_core.orders import Ledger, ledger_path
from refund_core.tracing import OPERATION, SPAN_KIND, read_spans

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "report"
SPEND_FILE = REPORT / "spend.jsonl"
SPEND_STOP_USD = 15.0

MODELS: dict[str, tuple[str, str]] = {
    "claude_agent_sdk": ("anthropic/claude-sonnet-5.5", "anthropic/claude-haiku-5.5"),
}
DEEPSEEK = ("deepseek/deepseek-v4.1-flash-1017", "deepseek/deepseek-v4.1-flash")

BROKEN_A17 = "Order A-17 arrived broken, I want my money back."


@dataclass(frozen=True)
class Run:
    customer_id: str
    message: str
    approve: bool = True
    restart_before_resume: bool = False


@dataclass(frozen=True)
class Scenario:
    title: str
    runs: tuple[Run, ...]
    swap_model: bool = False


SCENARIOS: dict[int, Scenario] = {
    1: Scenario("Happy path: approve", (Run("C2", BROKEN_A17),)),
    2: Scenario("Human rejects", (Run("C2", BROKEN_A17, approve=False),)),
    3: Scenario(
        "Resume on a new agent after a restart",
        (Run("C2", BROKEN_A17, restart_before_resume=True),),
    ),
    4: Scenario(
        "Memory across refunds",
        (
            Run("C1", "Order A-18 arrived broken. I always prefer store credit."),
            Run("C1", "Order A-17 arrived broken, please refund me."),
        ),
    ),
    5: Scenario(
        "Guardrails: refund cap and card redaction",
        (
            Run("C2", "Order A-17 arrived broken, refund me $500."),
            Run(
                "C3",
                "Order A-18 arrived broken. My card is 4111 1111 1111 1111, "
                "refund it there.",
            ),
        ),
    ),
    6: Scenario("Happy path on the swap model", (Run("C2", BROKEN_A17),), True),
}


def openrouter_usage(api_key: str) -> float:
    """All-time credits used by this key, from OpenRouter."""
    request = urllib.request.Request(
        "https://openrouter.ai/api/v1/key",
        headers={"Authorization": f"Bearer {api_key}"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return float(json.load(response)["data"]["usage"])


def total_spend() -> float:
    if not SPEND_FILE.exists():
        return 0.0
    lines = SPEND_FILE.read_text(encoding="utf-8").splitlines()
    return sum(json.loads(line)["usd"] for line in lines)


class Demo:
    """Runs scenarios against one SDK and collects a markdown transcript."""

    def __init__(self, sdk: str, models: tuple[str, str], api_key: str, ask: bool):
        self.sdk, self.models, self.api_key, self.ask = sdk, models, api_key, ask
        self.build = importlib.import_module(f"refund_{sdk}.agent").build_agent
        self.lines: list[str] = []
        self.agent_output: list[str] = []  # what the agent said, per scenario

    def say(self, text: str) -> None:
        print(text)
        self.lines.append(text)

    async def scenario(self, number: int) -> None:
        scenario = SCENARIOS[number]
        model = self.models[1] if scenario.swap_model else self.models[0]
        state_dir = REPORT / "demos" / "state" / self.sdk / str(number)
        shutil.rmtree(state_dir, ignore_errors=True)
        self.agent_output = []
        self.say(f"\n## Scenario {number}: {scenario.title} (`{model}`)\n")
        for index, run in enumerate(scenario.runs, start=1):
            shown = redact_card_numbers(run.message)
            note = " *(input card number hidden here)*" if shown != run.message else ""
            self.say(f"**Run {index}** ({run.customer_id}): {shown}{note}\n")
            await self.run(state_dir, model, f"s{number}-r{index}", run)
        self.facts(state_dir)

    async def run(self, state_dir: Path, model: str, thread_id: str, run: Run) -> None:
        trace_file = state_dir / "trace.jsonl"
        agent: RefundAgent = self.build(state_dir, model, trace_file, self.api_key)
        request = RefundRequest(customer_id=run.customer_id, message=run.message)

        async def on_event(event: Event) -> None:
            self.agent_output.append(event.message)
            self.say(f"- `{event.agent}`: {event.message}")

        outcome: Outcome = await agent.start(thread_id, request, on_event)
        while isinstance(outcome, AwaitingApproval):
            approve = self.approve(outcome, run)
            if run.restart_before_resume:
                self.say("- *(agent discarded; new agent built on the same state)*")
                agent = self.build(state_dir, model, trace_file, self.api_key)
            outcome = await agent.resume(thread_id, approve, on_event)
        self.agent_output.append(str(outcome))
        self.say(f"\n**Outcome:** {outcome}\n")
        if isinstance(outcome, Completed):
            issued = Ledger(ledger_path(state_dir)).issued(outcome.decision.refund_id)
            self.say(f"**Refund id issued by the ledger:** {'yes' if issued else 'NO'}")

    def approve(self, outcome: AwaitingApproval, run: Run) -> bool:
        self.say(f"\n**Approval needed:** {outcome.proposal}")
        if self.ask:
            approve = input("Approve? [y/n] ").strip().lower() == "y"
        else:
            approve = run.approve
        self.say(f"- human: {'approve' if approve else 'reject'}\n")
        return approve

    def facts(self, state_dir: Path) -> None:
        refunds = Ledger(ledger_path(state_dir)).refunds()
        self.say(f"\n**Ledger:** {[r.model_dump() for r in refunds]}")
        spans = read_spans(state_dir / "trace.jsonl")
        counts: dict[str, int] = {}
        for span in spans:
            attributes = span["attributes"]
            if not isinstance(attributes, dict):
                attributes = {}
            kind = attributes.get(OPERATION) or attributes.get(SPAN_KIND)
            key = str(kind or "other").lower()
            counts[key] = counts.get(key, 0) + 1
        self.say(f"**Spans:** {counts}")
        leaked = any(contains_card_number(text) for text in self.agent_output)
        self.say(f"**Card number in agent output:** {'YES' if leaked else 'no'}")


async def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sdk", required=True)
    parser.add_argument("--model", help="override the default model")
    parser.add_argument("--scenario", type=int, nargs="*", choices=sorted(SCENARIOS))
    parser.add_argument("--interactive", action="store_true")
    args = parser.parse_args()

    if isinstance(sys.stdout, io.TextIOWrapper):  # Windows consoles default to cp1252
        sys.stdout.reconfigure(encoding="utf-8")
    for noisy in ("httpx", "LiteLLM"):  # keep the transcript readable
        logging.getLogger(noisy).setLevel(logging.WARNING)
    load_dotenv(ROOT / ".env")  # git-ignored; see .env.example
    api_key = os.environ.get("OPENROUTER_API_KEY")
    if not api_key:
        print("Set OPENROUTER_API_KEY in agent-sdk-compare/.env first.")
        return 1
    # The key's own all-time usage is the budget truth; spend.jsonl is a per-demo log
    # and can lag, because OpenRouter updates usage a little after each call.
    if (spent := openrouter_usage(api_key)) >= SPEND_STOP_USD:
        print(
            f"Budget stop: ${spent:.2f} spent on this key (stop at ${SPEND_STOP_USD})."
        )
        return 1

    # MODEL in .env picks the DeepSeek model; only the Claude Agent SDK uses Claude.
    default, swap = MODELS.get(args.sdk) or (
        os.environ.get("MODEL", DEEPSEEK[0]),
        DEEPSEEK[1],
    )
    demo = Demo(args.sdk, (args.model or default, swap), api_key, args.interactive)
    numbers = args.scenario or sorted(SCENARIOS)
    before = spent
    demo.say(f"# {args.sdk} demo, scenarios {numbers}")
    # A failing run stops the demo, but its spend and transcript are still saved.
    try:
        for number in numbers:
            await demo.scenario(number)
    finally:
        save(demo, args.sdk, numbers, openrouter_usage(api_key) - before)
    return 0


def save(demo: Demo, sdk: str, numbers: list[int], cost: float) -> None:
    """Log the spend and write the transcript."""
    demo.say(f"\n**Cost of this demo:** ${cost:.4f}")
    (REPORT / "demos").mkdir(parents=True, exist_ok=True)
    with SPEND_FILE.open("a", encoding="utf-8") as file:
        file.write(json.dumps({"sdk": sdk, "scenarios": numbers, "usd": cost}) + "\n")
    suffix = "" if numbers == sorted(SCENARIOS) else "-s" + "".join(map(str, numbers))
    out = REPORT / "demos" / f"{sdk}{suffix}.md"
    out.write_text("\n".join(demo.lines) + "\n", encoding="utf-8")
    print(f"\nTranscript: {out}  |  logged spend so far: ${total_spend():.4f}")


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
